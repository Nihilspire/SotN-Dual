import java.io.FileOutputStream;
import java.util.Enumeration;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;

import jdk.internal.org.objectweb.asm.ClassReader;
import jdk.internal.org.objectweb.asm.ClassWriter;
import jdk.internal.org.objectweb.asm.Opcodes;
import jdk.internal.org.objectweb.asm.Type;
import jdk.internal.org.objectweb.asm.tree.*;

/**
 * Turns the SDK's android.jar, whose every method only throws "Stub!", into one that runs: each body becomes a call to fake.Fake.call(owner, name,
 * descriptor, this, arguments), and fake.Phone says what it does (tests/app, 0.14). Classes are left open: nothing final or abstract, every member
 * public, so the phone can make and call anything. Interfaces, enums and constants stay as they are. Uses the JDK's own copy of ASM:
 *   java --add-exports java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED --add-exports java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED
 *        Rewrite android.jar out.jar
 */
public class Rewrite implements Opcodes {
    static final String FAKE = "fake/Fake", OBJ = "Ljava/lang/Object;", STR = "Ljava/lang/String;";

    public static void main(String[] a) throws Exception {
        int n = 0;
        try (ZipFile z = new ZipFile(a[0]); ZipOutputStream o = new ZipOutputStream(new FileOutputStream(a[1]))) {
            o.setLevel(1);
            for (Enumeration<? extends ZipEntry> e = z.entries(); e.hasMoreElements();) {
                ZipEntry f = e.nextElement();
                String p = f.getName();
                if (!p.endsWith(".class") || !(p.startsWith("android/") || p.startsWith("javax/microedition/") || p.startsWith("dalvik/"))) continue;
                o.putNextEntry(new ZipEntry(p));
                o.write(one(z.getInputStream(f).readAllBytes()));
                o.closeEntry();
                n++;
            }
        }
        System.out.println(n + " classes rewritten");
    }

    static byte[] one(byte[] in) {
        ClassNode c = new ClassNode();
        new ClassReader(in).accept(c, 0);
        if ((c.access & (ACC_INTERFACE | ACC_ENUM)) != 0) return in;
        c.access = c.access & ~(ACC_FINAL | ACC_ABSTRACT) | ACC_PUBLIC;
        for (InnerClassNode i : c.innerClasses)
            if ((i.access & (ACC_INTERFACE | ACC_ENUM)) == 0) i.access = i.access & ~(ACC_FINAL | ACC_ABSTRACT | ACC_PROTECTED | ACC_PRIVATE) | ACC_PUBLIC;
        for (Object x : c.fields) { FieldNode f = (FieldNode) x; if (f.value == null) f.access &= ~ACC_FINAL; f.access = f.access & ~(ACC_PRIVATE | ACC_PROTECTED) | ACC_PUBLIC; }
        for (Object x : c.methods) body(c, (MethodNode) x);
        if (!c.superName.startsWith("android/")) state(c);
        ClassWriter w = new ClassWriter(ClassWriter.COMPUTE_MAXS);
        c.accept(w);
        return w.toByteArray();
    }

    /** a place for the phone to keep what an object is (fake.Thing) */
    static void state(ClassNode c) {
        c.fields.add(new FieldNode(ACC_PUBLIC | ACC_TRANSIENT, "$x", OBJ, null, null));
        c.interfaces.add("fake/Thing");
        MethodNode g = new MethodNode(ACC_PUBLIC, "$get", "()" + OBJ, null, null), s = new MethodNode(ACC_PUBLIC, "$set", "(" + OBJ + ")V", null, null);
        g.visitVarInsn(ALOAD, 0); g.visitFieldInsn(GETFIELD, c.name, "$x", OBJ); g.visitInsn(ARETURN); g.visitMaxs(1, 1);
        s.visitVarInsn(ALOAD, 0); s.visitVarInsn(ALOAD, 1); s.visitFieldInsn(PUTFIELD, c.name, "$x", OBJ); s.visitInsn(RETURN); s.visitMaxs(2, 2);
        c.methods.add(g); c.methods.add(s);
    }

    static void body(ClassNode c, MethodNode m) {
        if (m.name.equals("<clinit>")) return;
        m.access = m.access & ~(ACC_ABSTRACT | ACC_NATIVE | ACC_FINAL | ACC_SYNCHRONIZED | ACC_PRIVATE | ACC_PROTECTED) | ACC_PUBLIC;
        boolean st = (m.access & ACC_STATIC) != 0;
        InsnList il = new InsnList();
        if (m.name.equals("<init>")) {                      // the call to the class above stays, then the phone hears of the new object
            for (AbstractInsnNode n = m.instructions.getFirst(), next; n != null; n = next) {
                next = n.getNext();
                m.instructions.remove(n);
                if (n instanceof FrameNode) continue;
                il.add(n);
                if (n.getOpcode() == INVOKESPECIAL && ((MethodInsnNode) n).name.equals("<init>")
                        && (((MethodInsnNode) n).owner.equals(c.superName) || ((MethodInsnNode) n).owner.equals(c.name))) break;
            }
        }
        il.add(new LdcInsnNode(c.name));
        il.add(new LdcInsnNode(m.name));
        il.add(new LdcInsnNode(m.desc));
        il.add(st ? new InsnNode(ACONST_NULL) : new VarInsnNode(ALOAD, 0));
        Type[] as = Type.getArgumentTypes(m.desc);
        il.add(new IntInsnNode(SIPUSH, as.length));
        il.add(new TypeInsnNode(ANEWARRAY, "java/lang/Object"));
        for (int i = 0, v = st ? 0 : 1; i < as.length; i++) {
            il.add(new InsnNode(DUP));
            il.add(new IntInsnNode(SIPUSH, i));
            il.add(new VarInsnNode(as[i].getOpcode(ILOAD), v));
            box(il, as[i]);
            il.add(new InsnNode(AASTORE));
            v += as[i].getSize();
        }
        il.add(new MethodInsnNode(INVOKESTATIC, FAKE, "call", "(" + STR + STR + STR + OBJ + "[" + OBJ + ")" + OBJ, false));
        Type r = Type.getReturnType(m.desc);
        switch (r.getSort()) {
            case Type.VOID: il.add(new InsnNode(POP)); il.add(new InsnNode(RETURN)); break;
            case Type.OBJECT: case Type.ARRAY: il.add(new TypeInsnNode(CHECKCAST, r.getInternalName())); il.add(new InsnNode(ARETURN)); break;
            default:
                il.add(new MethodInsnNode(INVOKESTATIC, FAKE, "to" + r.getDescriptor(), "(" + OBJ + ")" + r.getDescriptor(), false));
                il.add(new InsnNode(r.getOpcode(IRETURN)));
        }
        m.instructions = il;
        m.tryCatchBlocks.clear();
        m.localVariables = null;
    }

    static void box(InsnList il, Type t) {
        String w;
        switch (t.getSort()) {
            case Type.BOOLEAN: w = "Boolean"; break;
            case Type.BYTE: w = "Byte"; break;
            case Type.CHAR: w = "Character"; break;
            case Type.SHORT: w = "Short"; break;
            case Type.INT: w = "Integer"; break;
            case Type.LONG: w = "Long"; break;
            case Type.FLOAT: w = "Float"; break;
            case Type.DOUBLE: w = "Double"; break;
            default: return;
        }
        il.add(new MethodInsnNode(INVOKESTATIC, "java/lang/" + w, "valueOf", "(" + t.getDescriptor() + ")Ljava/lang/" + w + ";", false));
    }
}
