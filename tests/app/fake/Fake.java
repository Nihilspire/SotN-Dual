package fake;

import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Where every Android call lands (sdk/Rewrite.java). What a call does is in Phone, under "Class.method" of the class that declares it or of one
 * above. A call with nothing there is a plain property (setX keeps a value, getX and isX give it back) or answers 0, false or null; each of
 * those is listed once in `plain`, so what the app leans on without the phone doing anything for it can be read.
 */
public final class Fake {
    public interface H { Object on(Object self, Object[] a) throws Throwable; }
    private static final Map<String, H> H = new ConcurrentHashMap<>(), found = new ConcurrentHashMap<>();
    static final Set<String> plain = java.util.Collections.synchronizedSet(new TreeSet<>());
    static void on(String names, H h) { for (String n : names.split(" ")) H.put(n, h); }

    public static Object call(String owner, String name, String desc, Object self, Object[] a) {
        String k = owner + '.' + name + desc;
        H h = found.get(k);
        if (h == null) { h = find(owner, name, desc); found.put(k, h); }
        try { return h.on(self, a); }
        catch (Throwable t) { throw Fake.<RuntimeException>sneak(t); }
    }
    @SuppressWarnings("unchecked") private static <T extends Throwable> T sneak(Throwable t) throws T { throw (T) t; }

    private static H find(final String owner, final String name, final String desc) {
        for (String o = owner; o != null; o = above(o)) {
            H h = H.get(simple(o) + '.' + name);
            if (h != null) return h;
            if (name.equals("<init>")) break;              // each class above has its own turn
        }
        final String ret = desc.substring(desc.indexOf(')') + 1);
        if (name.equals("<init>")) return (o, a) -> null;
        if (name.equals("hashCode")) return (o, a) -> System.identityHashCode(o);
        if (name.equals("equals")) return (o, a) -> o == a[0];
        if (name.equals("toString")) return (o, a) -> simple(owner) + '@' + Integer.toHexString(System.identityHashCode(o));
        plain.add(simple(owner) + '.' + name + desc);
        if (name.startsWith("set") && desc.indexOf(')') > 1) return (o, a) -> {
            if (o != null && a.length > 0) bag(o).put(name.substring(3), a[a.length - 1]);
            return self(o, ret);
        };
        if (name.startsWith("get") || name.startsWith("is"))
            return (o, a) -> o == null || a.length > 0 ? null : bag(o).get(name.substring(name.startsWith("get") ? 3 : 2));
        return (o, a) -> self(o, ret);
    }
    /** a builder's answer is itself */
    private static Object self(Object o, String ret) {
        return o != null && ret.startsWith("L") && !ret.equals("Ljava/lang/Object;") && isA(o.getClass(), ret.substring(1, ret.length() - 1).replace('/', '.')) ? o : null;
    }
    private static boolean isA(Class<?> c, String n) { for (; c != null; c = c.getSuperclass()) if (c.getName().equals(n)) return !n.equals("java.lang.String"); return false; }
    private static String simple(String o) { return o.substring(o.lastIndexOf('/') + 1); }
    private static String above(String o) {
        try { Class<?> s = Class.forName(o.replace('/', '.'), false, Fake.class.getClassLoader()).getSuperclass(); return s == null || !s.getName().startsWith("android.") ? null : s.getName().replace('.', '/'); }
        catch (Throwable t) { return null; }
    }

    /** a map that takes null as "nothing there" */
    static class Bag extends ConcurrentHashMap<String, Object> { @Override public Object put(String k, Object v) { return v == null ? remove(k) : super.put(k, v); } }
    private static final Map<Object, Map<String, Object>> side = java.util.Collections.synchronizedMap(new java.util.WeakHashMap<>());
    /** the plain values of an object: its own map, or one beside the class it has in Phone */
    @SuppressWarnings("unchecked") static Map<String, Object> bag(Object o) {
        Thing t = (Thing) o;
        synchronized (t) {
            Object x = t.$get();
            if (x == null) t.$set(x = new Bag());
            if (x instanceof Map) return (Map<String, Object>) x;
            if (x instanceof Phone.Has) return ((Phone.Has) x).bag();
            return side.computeIfAbsent(x, k -> new Bag());
        }
    }

    // a method's answer as what it promises
    public static boolean toZ(Object o) { return o instanceof Boolean && (Boolean) o; }
    public static int toI(Object o) { return o instanceof Number ? ((Number) o).intValue() : 0; }
    public static long toJ(Object o) { return o instanceof Number ? ((Number) o).longValue() : 0; }
    public static float toF(Object o) { return o instanceof Number ? ((Number) o).floatValue() : 0; }
    public static double toD(Object o) { return o instanceof Number ? ((Number) o).doubleValue() : 0; }
    public static short toS(Object o) { return o instanceof Number ? ((Number) o).shortValue() : 0; }
    public static byte toB(Object o) { return o instanceof Number ? ((Number) o).byteValue() : 0; }
    public static char toC(Object o) { return o instanceof Character ? (Character) o : 0; }
}
