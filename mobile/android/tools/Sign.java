import com.android.apksig.ApkSigner;
import com.android.apksig.ApkVerifier;
import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.security.cert.X509Certificate;
import java.util.*;

public class Sign {
    public static void main(String[] args) throws Exception {
        Path dir = Path.of(args[0]);
        KeyStore keys = KeyStore.getInstance("PKCS12");
        char[] password = Files.readString(dir.resolve("release.pass")).strip().toCharArray();
        try (InputStream stream = Files.newInputStream(dir.resolve("release.p12"))) {
            keys.load(stream, password);
        }
        PrivateKey key = (PrivateKey)keys.getKey("aanbraille", password);
        Arrays.fill(password, '\0');
        X509Certificate cert = (X509Certificate)keys.getCertificate("aanbraille");
        cert.checkValidity();
        ApkSigner.SignerConfig config = new ApkSigner.SignerConfig.Builder(
            "aanbraille", key, List.of(cert)).build();
        File output = new File(args[2]);
        new ApkSigner.Builder(List.of(config)).setInputApk(new File(args[1]))
            .setOutputApk(output).setDebuggableApkPermitted(false)
            .setV1SigningEnabled(false).setV2SigningEnabled(true)
            .setV3SigningEnabled(true).setV4SigningEnabled(false).build().sign();
        ApkVerifier.Result verification = new ApkVerifier.Builder(output).build().verify();
        if (!verification.isVerified() || !verification.isVerifiedUsingV2Scheme()
            || !verification.isVerifiedUsingV3Scheme() ||
            !verification.getSignerCertificates().equals(List.of(cert))) {
            throw new GeneralSecurityException("Invalid signature " + verification.getAllErrors());
        }
        System.out.println("APK signature verified (v2 and v3). Certificate SHA-256: " +
            HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(cert.getEncoded())));
    }
}
