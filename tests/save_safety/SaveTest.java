package com.jack.sotndual;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.util.Arrays;

public class SaveTest {
    public static void main(String[] args) throws Exception {
        CardAutosave c = new CardAutosave();
        for (int offset = 0; offset < 3; ++offset) {
            c.start(0, 1);
            int checks = 0;
            for (int frame = offset; frame <= 730; frame += 3) {
                if (!c.due(frame)) continue;
                ++checks;
                boolean write = c.shouldWrite(frame, 2);
                assert write == (checks == 2 || checks == 3);
                if (write) c.result(checks == 3);
            }
            assert checks == 4;
        }
        SaveFiles.Resume order = new SaveFiles.Resume();
        File f = new File("resume.state").getAbsoluteFile();
        long queued = order.capture();
        long leave = order.capture();
        byte[] newest = { 1, 2, 3 };
        SaveFiles.replace(f, new byte[]{ 4 });
        SaveFiles.replace(f, newest);
        assert !order.current(queued) && order.current(leave);
        assert Arrays.equals(newest, Files.readAllBytes(f.toPath()));
        File dir = new File("backup");
        SaveFiles.backup(dir, newest);
        SaveFiles.backup(dir, newest);
        assert dir.listFiles().length == 2;
        for (File copy : dir.listFiles()) assert Arrays.equals(newest, Files.readAllBytes(copy.toPath()));
        try { SaveFiles.backup(f, newest); throw new AssertionError(); } catch (IOException expected) {}
        try { SaveFiles.replace(dir.getAbsoluteFile(), newest); throw new AssertionError(); } catch (IOException expected) {}
        assert dir.listFiles().length == 2;
        System.out.println("PASS fast forward, retries, stale snapshots, backups and rename failure");
    }
}
