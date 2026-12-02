# AstroLab reference for `macos_app/AstroLabLauncher.m`

[Function index](../../README.md) · [Source file](../../../../macos_app/AstroLabLauncher.m)

## `findFreeLocalPort`

```objectivec
static int findFreeLocalPort(void)
```

> Probe IPv4 loopback ports 8766 through 8789, then ask the kernel for an ephemeral port.
> The probe closes its socket before returning. A failed ephemeral lookup falls back to 8766.

[Source](../../../../macos_app/AstroLabLauncher.m#L14-L43)

## `resolvePythonExecutable`

```objectivec
static NSString *resolvePythonExecutable(NSString *resDir, NSMutableDictionary<NSString *, NSString *> *envOut)
```

> Choose Python for the bundle at resDir and populate envOut for its backend process.
> Prefer the embedded runtime, then the developer environment hint, then installed Python executables.

[Source](../../../../macos_app/AstroLabLauncher.m#L47-L98)

## `AstroLabAppDelegate.init`

```objectivec
- (instancetype)init
```

> Create the queue for file paths received from macOS while the local backend is starting.

[Source](../../../../macos_app/AstroLabLauncher.m#L113-L118)

## `AstroLabAppDelegate.setupMenus`

```objectivec
- (void)setupMenus
```

> Install the application, File and Edit menus, including shortcuts for opening images and reloading Studio.

[Source](../../../../macos_app/AstroLabLauncher.m#L121-L150)

## `AstroLabAppDelegate.applicationDidFinishLaunching:`

```objectivec
- (void)applicationDidFinishLaunching:(NSNotification *)notification
```

> After Cocoa finishes launching, create the Studio window and web view, display startup status and start the backend.

[Source](../../../../macos_app/AstroLabLauncher.m#L153-L186)

## `AstroLabAppDelegate.startBackendServer`

```objectivec
- (void)startBackendServer
```

> Launch the Python backend on a local port with the user’s Application Support directory as its working directory.
> Capture output in ~/Library/Logs/AstroLab/server.log and start health checks after the process launches.

[Source](../../../../macos_app/AstroLabLauncher.m#L190-L231)

## `AstroLabAppDelegate.pollBackendHealthWithAttempt:logPath:`

```objectivec
- (void)pollBackendHealthWithAttempt:(int)attempt logPath:(NSString *)logPath
```

> Probe /api/health, starting at attempt 0. HTTP 200 opens Studio and releases queued files.
> Retry failed probes after 100 ms through attempt 80. If the process exits, show the tail of logPath.

[Source](../../../../macos_app/AstroLabLauncher.m#L235-L267)

## `AstroLabAppDelegate.postOpenLocalFile:`

```objectivec
- (void)postOpenLocalFile:(NSString *)filePath
```

> POST filePath to the local document-open endpoint and reload the Studio view when the request finishes.

[Source](../../../../macos_app/AstroLabLauncher.m#L270-L282)

## `AstroLabAppDelegate.flushPendingOpenFiles`

```objectivec
- (void)flushPendingOpenFiles
```

> Once the backend is ready, drain the queued paths and send an asynchronous open request for each file.

[Source](../../../../macos_app/AstroLabLauncher.m#L285-L292)

## `AstroLabAppDelegate.application:openFiles:`

```objectivec
- (void)application:(NSApplication *)sender openFiles:(NSArray<NSString *> *)filenames
```

> Queue the paths supplied by Finder, flush them if the backend is ready, and acknowledge receipt to Cocoa.

[Source](../../../../macos_app/AstroLabLauncher.m#L295-L299)

## `AstroLabAppDelegate.openDocumentDialog:`

```objectivec
- (void)openDocumentDialog:(id)sender
```

> Show a file-only, multi-selection panel. Submit each selected local path to the backend when the user confirms.

[Source](../../../../macos_app/AstroLabLauncher.m#L302-L312)

## `AstroLabAppDelegate.openInExternalBrowser:`

```objectivec
- (void)openInExternalBrowser:(id)sender
```

> Open Studio’s loopback URL in the default browser once a positive server port has been assigned.

[Source](../../../../macos_app/AstroLabLauncher.m#L315-L320)

## `AstroLabAppDelegate.reloadWebView:`

```objectivec
- (void)reloadWebView:(id)sender
```

> Handle the Reload menu action by reloading the current Studio page in the embedded web view.

[Source](../../../../macos_app/AstroLabLauncher.m#L323-L325)

## `AstroLabAppDelegate.webView:runOpenPanelWithParameters:initiatedByFrame:completionHandler:`

```objectivec
- (void)webView:(WKWebView *)webView runOpenPanelWithParameters:(WKOpenPanelParameters *)parameters initiatedByFrame:(WKFrameInfo *)frame completionHandler:(void (^)(NSArray<NSURL *> *URLs))completionHandler
```

> Present a native file chooser for an HTML file input, honoring WebKit’s directory and multiple-selection flags.
> Pass the selected URLs to completionHandler on confirmation, or nil on cancellation.

[Source](../../../../macos_app/AstroLabLauncher.m#L329-L340)

## `AstroLabAppDelegate.applicationShouldTerminateAfterLastWindowClosed:`

```objectivec
- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)sender
```

> Tell Cocoa to quit AstroLab when the last Studio window closes, triggering applicationWillTerminate:.

[Source](../../../../macos_app/AstroLabLauncher.m#L343-L345)

## `AstroLabAppDelegate.applicationWillTerminate:`

```objectivec
- (void)applicationWillTerminate:(NSNotification *)notification
```

> As Cocoa quits, send a termination request to the backend task if it is still running.

[Source](../../../../macos_app/AstroLabLauncher.m#L348-L352)

## `main`

```objectivec
int main(int argc, const char *argv[])
```

> For --help or --clean-smoke-test, replace the launcher with the Python entry point and forward all arguments.
> For a desktop launch, install the application delegate and run the Cocoa event loop.

[Source](../../../../macos_app/AstroLabLauncher.m#L358-L395)
