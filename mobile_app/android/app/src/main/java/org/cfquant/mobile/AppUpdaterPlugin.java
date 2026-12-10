package org.cfquant.mobile;

import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import androidx.core.content.FileProvider;
import com.getcapacitor.*;
import com.getcapacitor.annotation.CapacitorPlugin;
import org.json.*;
import java.io.*;
import java.net.URL;
import javax.net.ssl.HttpsURLConnection;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

@CapacitorPlugin(name = "AppUpdater")
public class AppUpdaterPlugin extends Plugin {
    private static final String SITE = "https://cfquant.org";
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final AtomicBoolean busy = new AtomicBoolean(false);
    private volatile boolean cancelled;
    private volatile HttpsURLConnection connection;
    private JSONObject release;
    private File prepared;

    private interface Job { void run() throws Exception; }
    private void execute(PluginCall call, Job job) {
        if (!busy.compareAndSet(false, true)) { call.reject("正在处理更新，请稍候"); return; }
        cancelled = false;
        worker.execute(() -> {
            try { job.run(); }
            catch (Exception error) { call.reject(cancelled ? "已取消更新下载" : "更新未完成：" + error.getMessage()); }
            finally { busy.set(false); }
        });
    }

    @SuppressWarnings("deprecation")
    private PackageInfo installed() throws Exception {
        return getContext().getPackageManager().getPackageInfo(getContext().getPackageName(), PackageManager.GET_SIGNATURES);
    }
    @SuppressWarnings("deprecation")
    private long versionCode(PackageInfo info) { return Build.VERSION.SDK_INT >= 28 ? info.getLongVersionCode() : info.versionCode; }
    private File base() { return new File(getContext().getApplicationInfo().sourceDir); }
    private File directory() throws IOException {
        File root = new File(getContext().getCacheDir(), "updates");
        if (!root.isDirectory() && !root.mkdirs()) throw new IOException("无法创建更新目录");
        return root;
    }
    private HttpsURLConnection open(String path) throws Exception {
        if (!path.equals("/api/mobile/releases/latest") && !path.matches("/api/mobile/files/[a-f0-9]{64}\\.(apk|cfdiff)"))
            throw new IOException("更新地址无效");
        HttpsURLConnection request = (HttpsURLConnection) new URL(SITE + path).openConnection();
        request.setInstanceFollowRedirects(false);
        request.setConnectTimeout(10000); request.setReadTimeout(20000);
        request.setRequestProperty("Accept-Encoding", "identity");
        connection = request;
        return request;
    }
    private JSONObject manifest() throws Exception {
        HttpsURLConnection request = open("/api/mobile/releases/latest");
        try {
            if (request.getResponseCode() != 200) throw new IOException("暂时无法读取官网更新信息");
            ByteArrayOutputStream body = new ByteArrayOutputStream();
            try (InputStream stream = request.getInputStream()) {
                byte[] buffer = new byte[4096]; int count;
                while ((count = stream.read(buffer)) != -1) {
                    if (body.size() + count > 128 * 1024) throw new IOException("更新信息过大");
                    body.write(buffer, 0, count);
                }
            }
            JSONObject response = new JSONObject(body.toString("UTF-8"));
            if (!response.optBoolean("ok")) throw new IOException("官网更新信息不可用");
            return response.optJSONObject("release");
        } finally { request.disconnect(); connection = null; }
    }
    private void validateArtifact(JSONObject artifact, String extension) throws Exception {
        String hash = artifact.getString("sha256"); long size = artifact.getLong("size");
        if (!hash.matches("[a-f0-9]{64}") || size <= 0 || size > ApkDelta.MAX_APK ||
            !artifact.getString("url").equals("/api/mobile/files/" + hash + "." + extension))
            throw new IOException("更新文件信息不完整");
    }
    private JSONObject delta(JSONObject value, String baseHash) throws Exception {
        JSONArray deltas = value.optJSONArray("deltas");
        for (int i = 0; deltas != null && i < Math.min(deltas.length(), 20); i++) {
            JSONObject entry = deltas.getJSONObject(i);
            if (baseHash.equals(entry.optString("base_sha256")) && "CFQDLT01".equals(entry.optString("format"))) {
                validateArtifact(entry, "cfdiff");
                if (entry.getLong("size") < value.getJSONObject("apk").getLong("size")) return entry;
            }
        }
        return null;
    }
    @PluginMethod
    public void check(PluginCall call) {
        execute(call, () -> {
            release = null; prepared = null;
            PackageInfo current = installed();
            JSONObject value = manifest();
            JSObject response = new JSObject();
            response.put("currentVersion", current.versionName); response.put("currentVersionCode", versionCode(current));
            response.put("available", false);
            if (value != null) {
                if (!getContext().getPackageName().equals(value.getString("package_id"))) throw new IOException("更新包名不匹配");
                validateArtifact(value.getJSONObject("apk"), "apk");
                if (value.getLong("version_code") > versionCode(current)) {
                    if (value.getInt("min_sdk") > Build.VERSION.SDK_INT) response.put("message", "新版需要更高版本的 Android");
                    else {
                        JSONObject patch = delta(value, ApkDelta.sha256(base()));
                        release = value;
                        response.put("available", true); response.put("release", value);
                        response.put("mode", patch == null ? "full" : "delta");
                        response.put("downloadSize", (patch == null ? value.getJSONObject("apk") : patch).getLong("size"));
                    }
                }
            }
            call.resolve(response);
        });
    }
    private void progress(String stage, long received, long total) {
        JSObject event = new JSObject(); event.put("stage", stage); event.put("received", received); event.put("total", total);
        notifyListeners("progress", event);
    }
    private File download(JSONObject artifact, String extension, String stage) throws Exception {
        validateArtifact(artifact, extension);
        String hash = artifact.getString("sha256"); long size = artifact.getLong("size");
        File complete = new File(directory(), hash + "." + extension);
        if (complete.isFile() && complete.length() == size && ApkDelta.sha256(complete).equals(hash)) return complete;
        File partial = new File(directory(), hash + "." + extension + ".part");
        if (partial.length() >= size) partial.delete();
        long offset = partial.length();
        HttpsURLConnection request = open(artifact.getString("url"));
        if (offset > 0) request.setRequestProperty("Range", "bytes=" + offset + "-");
        try {
            int status = request.getResponseCode();
            if (status == 200) offset = 0;
            else if (status != 206 || !Objects.equals(request.getHeaderField("Content-Range"), "bytes " + offset + "-" + (size - 1) + "/" + size))
                throw new IOException("下载响应无效，请稍后重试");
            try (InputStream input = request.getInputStream(); RandomAccessFile output = new RandomAccessFile(partial, "rw")) {
                output.setLength(offset); output.seek(offset);
                byte[] buffer = new byte[65536]; int count; long lastEvent = 0;
                while ((count = input.read(buffer)) != -1) {
                    if (cancelled || Thread.currentThread().isInterrupted()) throw new InterruptedIOException("下载已取消");
                    if (offset + count > size) { partial.delete(); throw new IOException("下载文件超出预期大小"); }
                    output.write(buffer, 0, count); offset += count;
                    if (System.currentTimeMillis() - lastEvent > 150) { progress(stage, offset, size); lastEvent = System.currentTimeMillis(); }
                }
                output.getFD().sync();
            }
            if (offset != size) throw new IOException("下载未完成，可以重试续传");
            if (!ApkDelta.sha256(partial).equals(hash)) { partial.delete(); throw new IOException("下载校验失败，请重试"); }
            if (complete.exists() && !complete.delete()) throw new IOException("无法替换更新缓存");
            if (!partial.renameTo(complete)) throw new IOException("无法保存更新文件");
            progress(stage, size, size);
            return complete;
        } finally { request.disconnect(); connection = null; }
    }
    @SuppressWarnings("deprecation")
    private Set<String> certificates(PackageInfo info) throws Exception {
        if (info == null || info.signatures == null || info.signatures.length == 0) throw new IOException("无法验证安装包签名");
        Set<String> values = new HashSet<>();
        for (android.content.pm.Signature signature : info.signatures)
            values.add(ApkDelta.hex(MessageDigest.getInstance("SHA-256").digest(signature.toByteArray())));
        return values;
    }
    @SuppressWarnings("deprecation")
    private void verify(File apk, JSONObject expected) throws Exception {
        JSONObject artifact = expected.getJSONObject("apk");
        if (apk.length() != artifact.getLong("size") || !ApkDelta.sha256(apk).equals(artifact.getString("sha256")))
            throw new IOException("安装包完整性校验失败");
        PackageInfo target = getContext().getPackageManager().getPackageArchiveInfo(apk.getAbsolutePath(), PackageManager.GET_SIGNATURES);
        PackageInfo current = installed();
        if (target == null || !current.packageName.equals(target.packageName) || versionCode(target) != expected.getLong("version_code") ||
            versionCode(target) <= versionCode(current) || !certificates(target).equals(certificates(current)))
            throw new IOException("安装包签名、包名或版本不匹配，已停止安装");
    }
    @PluginMethod
    public void prepare(PluginCall call) {
        execute(call, () -> {
            if (release == null) throw new IOException("请先检查更新");
            prepared = null;
            JSONObject value = release, apk = value.getJSONObject("apk");
            File root = directory();
            if (root.getUsableSpace() < apk.getLong("size") * 3 + 10 * 1024 * 1024) throw new IOException("设备剩余空间不足");
            JSONObject patch = delta(value, ApkDelta.sha256(base()));
            File result = null;
            if (patch != null) {
                try {
                    File differential = download(patch, "cfdiff", "downloading_delta");
                    if (cancelled) throw new InterruptedIOException();
                    progress("applying", 0, 0);
                    result = new File(root, apk.getString("sha256") + ".apk");
                    ApkDelta.apply(base(), differential, result, apk.getString("sha256"), apk.getLong("size"));
                    verify(result, value);
                } catch (Exception error) {
                    if (cancelled) throw error;
                    if (result != null) result.delete();
                    result = null; progress("fallback", 0, apk.getLong("size"));
                }
            }
            if (result == null) result = download(apk, "apk", "downloading_full");
            if (cancelled) throw new InterruptedIOException();
            progress("verifying", 0, 0); verify(result, value); prepared = result;
            // Keep only this verified APK; failed/interrupted downloads remain resumable until success.
            File[] files = root.listFiles();
            if (files != null) for (File file : files) if (!file.equals(result) && file.getName().matches("[a-f0-9]{64}\\.(apk|cfdiff)(\\.part)?")) file.delete();
            progress("ready", apk.getLong("size"), apk.getLong("size"));
            call.resolve();
        });
    }
    @PluginMethod
    public void cancel(PluginCall call) {
        cancelled = true;
        HttpsURLConnection active = connection; if (active != null) active.disconnect();
        call.resolve();
    }
    @PluginMethod
    public void install(PluginCall call) {
        execute(call, () -> {
            if (prepared == null || release == null) throw new IOException("请先下载更新");
            verify(prepared, release);
            final File apk = prepared;
            getActivity().runOnUiThread(() -> {
                try {
                    JSObject result = new JSObject();
                    if (Build.VERSION.SDK_INT >= 26 && !getContext().getPackageManager().canRequestPackageInstalls()) {
                        Intent settings = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + getContext().getPackageName()));
                        getActivity().startActivity(settings); result.put("needsPermission", true);
                    } else {
                        Uri uri = FileProvider.getUriForFile(getContext(), getContext().getPackageName() + ".fileprovider", apk);
                        Intent install = new Intent(Intent.ACTION_VIEW).setDataAndType(uri, "application/vnd.android.package-archive")
                            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
                        getActivity().startActivity(install); result.put("needsPermission", false);
                    }
                    call.resolve(result);
                } catch (Exception error) { call.reject("无法打开系统安装页面，请从官网下载完整安装包"); }
            });
        });
    }
    @Override protected void handleOnDestroy() {
        cancelled = true; HttpsURLConnection active = connection; if (active != null) active.disconnect();
        worker.shutdownNow(); super.handleOnDestroy();
    }
}
