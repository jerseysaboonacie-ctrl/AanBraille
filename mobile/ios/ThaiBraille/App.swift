import UIKit

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {}

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession,
               options connectionOptions: UIScene.ConnectionOptions) {
        guard let windowScene = scene as? UIWindowScene else { return }
        let window = UIWindow(windowScene: windowScene)
        let reader = ReaderController()
        window.rootViewController = reader
        self.window = window
        window.makeKeyAndVisible()
        if let item = connectionOptions.urlContexts.first {
            reader.openDocument(item.url)
        }
    }

    func scene(_ scene: UIScene, openURLContexts contexts: Set<UIOpenURLContext>) {
        guard let url = contexts.first?.url else { return }
        (window?.rootViewController as? ReaderController)?.openDocument(url)
    }

    func sceneDidEnterBackground(_ scene: UIScene) {
        (window?.rootViewController as? ReaderController)?.stopMedia()
        // Keep student worksheets out of the system's app-switcher snapshot.
        window?.rootViewController?.view.isHidden = true
    }

    func sceneWillEnterForeground(_ scene: UIScene) {
        window?.rootViewController?.view.isHidden = false
    }
}
