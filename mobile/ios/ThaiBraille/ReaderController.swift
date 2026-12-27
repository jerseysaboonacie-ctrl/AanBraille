import UIKit
import WebKit
import AVFAudio

// The application ships its complete reader in the signed bundle. Only this
// document can reach native features. Never navigate the reader to a website.
final class ReaderController: UIViewController, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {
    private let page = Bundle.main.url(forResource: "index", withExtension: "html", subdirectory: "release")
    private var reader: WKWebView!
    private var exports: [ObjectIdentifier: URL] = [:]
    private var ready = false
    private var pendingDocument: URL?
    private var anchor: CGRect {
        CGRect(x: view.bounds.midX, y: view.bounds.midY, width: 1, height: 1)
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        guard let page else {
            let error = UILabel()
            error.text = "ThaiBraille could not load its bundled reader."
            error.textAlignment = .center
            error.numberOfLines = 0
            error.frame = view.bounds
            error.autoresizingMask = [.flexibleWidth, .flexibleHeight]
            view.addSubview(error)
            return
        }

        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        config.mediaTypesRequiringUserActionForPlayback = []
        let printer = PrintHandler()
        printer.owner = self
        config.userContentController.add(printer, name: "printWorksheet")
        let setup = """
        window.print = () => window.webkit.messageHandlers.printWorksheet.postMessage(null);
        // The native app only offers installed voices, even when online.
        const deviceOnly = document.getElementById('offlineSpeech');
        if (deviceOnly) {
          deviceOnly.checked = true;
          deviceOnly.hidden = true;
          deviceOnly.addEventListener('click', e => e.preventDefault());
        }
        // iOS may filter unknown .brf extensions in Files. The reader already
        // validates file size, encoding and the Braille alphabet before import.
        document.getElementById('brfFileInput')?.removeAttribute('accept');
        // Some versions of WebKit restrict live video on file URLs. Use the
        // native still camera and the very same photo import pipeline there.
        if (!navigator.mediaDevices?.getUserMedia) {
          window.startLiveCamera = () => {
            const input = document.createElement('input');
            input.type = 'file';
            input.accept = 'image/*';
            input.capture = 'environment';
            input.onchange = () => { if (input.files[0]) loadModalImageFile(input.files[0]); };
            input.click();
          };
        }
        """
        config.userContentController.addUserScript(WKUserScript(
            source: setup, injectionTime: .atDocumentEnd, forMainFrameOnly: true))
        let web = WKWebView(frame: .zero, configuration: config)
        reader = web
        web.navigationDelegate = self
        web.uiDelegate = self
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(web)
        let safe = view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            web.topAnchor.constraint(equalTo: safe.topAnchor),
            web.bottomAnchor.constraint(equalTo: safe.bottomAnchor),
            web.leadingAnchor.constraint(equalTo: safe.leadingAnchor),
            web.trailingAnchor.constraint(equalTo: safe.trailingAnchor)
        ])
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio, options: [.mixWithOthers])
        web.loadFileURL(page, allowingReadAccessTo: page.deletingLastPathComponent())
    }

    func stopMedia() {
        reader?.evaluateJavaScript("window.stopLiveCamera?.(); window.stopNarration?.();", completionHandler: nil)
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        ready = false
        if let page {
            webView.loadFileURL(page, allowingReadAccessTo: page.deletingLastPathComponent())
        }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard webView.url == page else { return }
        ready = true
        if let pendingDocument {
            self.pendingDocument = nil
            openDocument(pendingDocument)
        }
        #if DEBUG && targetEnvironment(simulator)
        checkSimulatorReader()
        #endif
    }

    // Files can send an external security-scoped URL before the local HTML
    // finishes loading. Open read-only and ask for confirmation in the same
    // preview used by the reader's own Import button.
    func openDocument(_ url: URL) {
        guard url.isFileURL, ["brf", "brl"].contains(url.pathExtension.lowercased()) else { return }
        guard ready else {
            pendingDocument = url
            return
        }
        DispatchQueue.global(qos: .userInitiated).async {
            let text = Self.readDocument(url)
            DispatchQueue.main.async { [weak self] in
                guard let self, self.reader.url == self.page else { return }
                guard let text else {
                    self.dialog("เปิดไม่ได้ โปรดเลือกไฟล์ UTF-8 ขนาดไม่เกิน 64 KB / Choose a readable UTF-8 file up to 64 KB.",
                                confirm: false) { _ in }
                    return
                }
                self.reader.callAsyncJavaScript("""
                    openBrfImport();
                    const file = new File([text], name);
                    await loadBrfFile(document.getElementById('brfFileInput'), file);
                    """, arguments: ["name": "Document." + url.pathExtension.lowercased(), "text": text],
                    in: nil, in: .page) { [weak self] result in
                        if case .failure = result {
                            self?.dialog("โปรดลองนำเข้าจากแอป / Try Import in the reader.", confirm: false) { _ in }
                        }
                    }
            }
        }
    }

    private nonisolated static func readDocument(_ url: URL) -> String? {
        let scoped = url.startAccessingSecurityScopedResource()
        defer { if scoped { url.stopAccessingSecurityScopedResource() } }
        var text: String?
        NSFileCoordinator().coordinate(readingItemAt: url, options: [], error: nil) { local in
            guard let file = try? FileHandle(forReadingFrom: local) else { return }
            defer { try? file.close() }
            let limit = 64 * 1024
            guard let data = try? file.read(upToCount: limit + 1), data.count <= limit else { return }
            text = String(data: data, encoding: .utf8)
        }
        return text
    }

    #if DEBUG && targetEnvironment(simulator)
    // Only enabled on a freshly launched test simulator. The marker contains
    // a pass/fail status, never a document or device identifier.
    private func checkSimulatorReader() {
        guard let mode = ProcessInfo.processInfo.environment["THAIBRAILLE_CAPTURE"],
              ["home", "translation"].contains(mode) else { return }
        let marker = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("reader-" + mode + ".txt")
        reader.callAsyncJavaScript(#"""
            const studio = document.getElementById('viewStudio');
            if (location.protocol !== 'file:' || !studio?.getBoundingClientRect().width ||
                !document.getElementById('offlineSpeech').checked || typeof runCanvasObr !== 'function') return false;
            const cells = decodeBrf('SW>SD2\nIR]FR2YN\nKOVUC,N', true);
            const expected = 'สวัสดี\nโรงเรียน\nขอบคุณ';
            if (translateBrailleAuto(cells, 'th', false, true, '1').text !== expected ||
                translateBrailleAuto('⠛⠺', 'th', false, true, '2').text !== 'กล่าวว่า') return false;
            if (mode === 'translation') {
                applyImportedBraille(cells, false, '1');
                const result = document.getElementById('mainResultDisplay');
                if (result.textContent.trim() !== expected || !result.getBoundingClientRect().width) return false;
                result.scrollIntoView({block:'center', behavior:'instant'});
            }
            return true;
            """#, arguments: ["mode": mode], in: nil, in: .page) { result in
                let ok = (try? result.get() as? Bool) == true
                try? (ok ? "ready" : "failed").write(to: marker, atomically: true, encoding: .utf8)
            }
    }
    #endif

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { decisionHandler(.cancel); return }
        if url == page && action.targetFrame?.isMainFrame == true {
            decisionHandler(.allow)
        } else if webView.url == page && action.sourceFrame.isMainFrame &&
                    action.shouldPerformDownload && url.scheme == "blob" {
            decisionHandler(.download)
        } else {
            decisionHandler(.cancel)
            guard action.navigationType == .linkActivated, action.sourceFrame.isMainFrame,
                  webView.url == page, url.scheme == "https" else { return }
            if url.host == "liblouis.io" ||
                url.absoluteString == "https://jerseysaboonacie-ctrl.github.io/AanBraille/privacy.html" ||
                url.absoluteString == "https://github.com/jerseysaboonacie-ctrl/AanBraille/issues" {
                UIApplication.shared.open(url)
            }
        }
    }

    func webView(_ webView: WKWebView, requestMediaCapturePermissionFor origin: WKSecurityOrigin,
                 initiatedByFrame frame: WKFrameInfo, type: WKMediaCaptureType,
                 decisionHandler: @escaping (WKPermissionDecision) -> Void) {
        let camera = type == .camera && frame.isMainFrame && webView.url == page && origin.protocol == "file"
        decisionHandler(camera ? .prompt : .deny)
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        dialog(message, confirm: false) { _ in completionHandler() }
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        dialog(message, confirm: true, completion: completionHandler)
    }

    private func dialog(_ message: String, confirm: Bool, completion: @escaping (Bool) -> Void) {
        guard presentedViewController == nil else { completion(false); return }
        let alert = UIAlertController(title: "ThaiBraille", message: message, preferredStyle: .alert)
        if confirm {
            alert.addAction(UIAlertAction(title: "ยกเลิก / Cancel", style: .cancel) { _ in completion(false) })
        }
        alert.addAction(UIAlertAction(title: "ตกลง / OK", style: .default) { _ in completion(true) })
        present(alert, animated: true)
    }

    fileprivate func printWorksheet() {
        guard reader.url == page, presentedViewController == nil else { return }
        guard UIPrintInteractionController.isPrintingAvailable else {
            dialog("ไม่พบระบบพิมพ์ / Printing unavailable.", confirm: false) { _ in }
            return
        }
        let printer = UIPrintInteractionController.shared
        let info = UIPrintInfo(dictionary: nil)
        info.jobName = "ThaiBraille"
        info.outputType = .general
        printer.printInfo = info
        printer.printFormatter = reader.viewPrintFormatter()
        if traitCollection.userInterfaceIdiom == .pad {
            printer.present(from: anchor, in: view, animated: true, completionHandler: nil)
        } else {
            printer.present(animated: true, completionHandler: nil)
        }
    }

    // Handle local Blob exports without passing student content through a
    // JavaScript message channel or allowing arbitrary network downloads.
    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction,
                 didBecome download: WKDownload) {
        download.delegate = self
    }

    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse,
                  suggestedFilename: String, completionHandler: @escaping (URL?) -> Void) {
        let file = URL(fileURLWithPath: suggestedFilename)
        guard file.lastPathComponent == suggestedFilename,
              ["brf", "csv", "json", "jpg"].contains(file.pathExtension.lowercased()) else {
            completionHandler(nil)
            exportFailed()
            return
        }
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        do {
            try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
            let url = directory.appendingPathComponent(suggestedFilename)
            exports[ObjectIdentifier(download)] = url
            completionHandler(url)
        } catch {
            completionHandler(nil)
            exportFailed()
        }
    }

    func downloadDidFinish(_ download: WKDownload) {
        guard let file = exports.removeValue(forKey: ObjectIdentifier(download)) else { return }
        let cleanup = { try? FileManager.default.removeItem(at: file.deletingLastPathComponent()) }
        guard presentedViewController == nil else {
            _ = cleanup()
            exportFailed()
            return
        }
        let share = UIActivityViewController(activityItems: [file], applicationActivities: nil)
        share.popoverPresentationController?.sourceView = view
        share.popoverPresentationController?.sourceRect = anchor
        share.completionWithItemsHandler = { _, _, _, _ in _ = cleanup() }
        present(share, animated: true)
    }

    func download(_ download: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        if let file = exports.removeValue(forKey: ObjectIdentifier(download)) {
            try? FileManager.default.removeItem(at: file.deletingLastPathComponent())
        }
        exportFailed()
    }

    private func exportFailed() {
        dialog("บันทึกไฟล์ไม่ได้ / Unable to save this file.", confirm: false) { _ in }
    }
}

private final class PrintHandler: NSObject, WKScriptMessageHandler {
    weak var owner: ReaderController?

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame else { return }
        owner?.printWorksheet()
    }
}
