package com.jack.sotndual;

/** Called between frames. Keep a dirty card pending until it settles and storage confirms the write. */
final class CardAutosave {
    private long next, hash;
    private boolean pending;

    void start(long frame, long initialHash) {
        next = frame + 180;
        hash = initialHash;
        pending = true; // write a new blank card too
    }

    boolean due(long frame) { return frame >= next; }

    boolean shouldWrite(long frame, long value) {
        next = frame + 180;
        if (value != hash) {
            hash = value;
            pending = true;
            return false;
        }
        return pending && value != 0;
    }

    void result(boolean saved) { pending = !saved; }
}
