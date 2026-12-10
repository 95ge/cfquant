package org.cfquant.mobile;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.zip.GZIPInputStream;

/** Bounded streaming reconstruction of a signed APK. Has no Android dependency. */
public final class ApkDelta {
    public static final long MAX_APK = 256L * 1024 * 1024;
    private ApkDelta() {}

    public static String hex(byte[] bytes) {
        StringBuilder output = new StringBuilder(bytes.length * 2);
        for (byte value : bytes) output.append(String.format(java.util.Locale.ROOT, "%02x", value & 255));
        return output.toString();
    }

    public static String sha256(File file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[65536];
        try (InputStream input = new FileInputStream(file)) {
            int count;
            while ((count = input.read(buffer)) != -1) digest.update(buffer, 0, count);
        }
        return hex(digest.digest());
    }

    public static void apply(File base, File patch, File output, String expectedHash, long expectedSize) throws Exception {
        if (expectedSize <= 0 || expectedSize > MAX_APK || base.length() > MAX_APK ||
            output.getCanonicalFile().equals(base.getCanonicalFile())) throw new IOException("Invalid APK size or output");
        boolean success = false;
        try (DataInputStream input = new DataInputStream(new BufferedInputStream(new GZIPInputStream(new FileInputStream(patch))));
             RandomAccessFile source = new RandomAccessFile(base, "r")) {
            byte[] magic = new byte[8], baseHash = new byte[32], targetHash = new byte[32];
            input.readFully(magic); input.readFully(baseHash); input.readFully(targetHash);
            if (!Arrays.equals(magic, "CFQDLT01".getBytes(StandardCharsets.US_ASCII)) ||
                !hex(baseHash).equals(sha256(base)) || !hex(targetHash).equals(expectedHash) || input.readLong() != expectedSize)
                throw new IOException("Patch identity mismatch");
            int operations = input.readInt();
            if (operations < 1 || operations > 200000) throw new IOException("Invalid operation count");
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            long written = 0;
            byte[] buffer = new byte[65536];
            try (FileOutputStream target = new FileOutputStream(output)) {
                for (int i = 0; i < operations; i++) {
                    if (Thread.currentThread().isInterrupted()) throw new InterruptedIOException("Cancelled");
                    int kind = input.readUnsignedByte();
                    if (kind != 0 && kind != 1) throw new IOException("Invalid operation");
                    long offset = kind == 0 ? input.readLong() : 0;
                    long length = input.readLong();
                    if (length <= 0 || length > expectedSize - written ||
                        (kind == 0 && (offset < 0 || offset > source.length() || length > source.length() - offset)))
                        throw new IOException("Patch range is out of bounds");
                    if (kind == 0) source.seek(offset);
                    long remaining = length;
                    while (remaining > 0) {
                        int count = (int) Math.min(buffer.length, remaining);
                        if (kind == 0) source.readFully(buffer, 0, count); else input.readFully(buffer, 0, count);
                        target.write(buffer, 0, count); digest.update(buffer, 0, count);
                        remaining -= count;
                    }
                    written += length;
                }
                if (written != expectedSize || input.read() != -1 || !hex(digest.digest()).equals(expectedHash))
                    throw new IOException("Reconstructed APK checksum mismatch");
                target.getFD().sync();
            }
            success = true;
        } finally { if (!success) output.delete(); }
    }
}
