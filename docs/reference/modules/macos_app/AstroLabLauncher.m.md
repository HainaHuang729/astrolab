# AstroLab reference for `macos_app/AstroLabLauncher.m`

[Function index](../../README.md) · [Source file](../../../../macos_app/AstroLabLauncher.m)

## `findFreeLocalPort`

```objectivec
static int findFreeLocalPort(void)
```

[Source](../../../../macos_app/AstroLabLauncher.m#L12-L41)

## `resolvePythonExecutable`

```objectivec
static NSString *resolvePythonExecutable(NSString *resDir, NSMutableDictionary<NSString *, NSString *> *envOut)
```

[Source](../../../../macos_app/AstroLabLauncher.m#L43-L94)

## `AstroLabAppDelegate.init`

```objectivec
- (instancetype)init
```

[Source](../../../../macos_app/AstroLabLauncher.m#L108-L113)

## `AstroLabAppDelegate.setupMenus`

```objectivec
- (void)setupMenus
```

[Source](../../../../macos_app/AstroLabLauncher.m#L115-L144)

## `AstroLabAppDelegate.applicationDidFinishLaunching:`

```objectivec
- (void)applicationDidFinishLaunching:(NSNotification *)notification
```

[Source](../../../../macos_app/AstroLabLauncher.m#L146-L179)

## `AstroLabAppDelegate.startBackendServer`

```objectivec
- (void)startBackendServer
```

[Source](../../../../macos_app/AstroLabLauncher.m#L181-L222)

## `AstroLabAppDelegate.pollBackendHealthWithAttempt:logPath:`

```objectivec
- (void)pollBackendHealthWithAttempt:(int)attempt logPath:(NSString *)logPath
```

[Source](../../../../macos_app/AstroLabLauncher.m#L224-L256)

## `AstroLabAppDelegate.postOpenLocalFile:`

```objectivec
- (void)postOpenLocalFile:(NSString *)filePath
```

[Source](../../../../macos_app/AstroLabLauncher.m#L258-L270)

## `AstroLabAppDelegate.flushPendingOpenFiles`

```objectivec
- (void)flushPendingOpenFiles
```

[Source](../../../../macos_app/AstroLabLauncher.m#L272-L279)

## `AstroLabAppDelegate.application:openFiles:`

```objectivec
- (void)application:(NSApplication *)sender openFiles:(NSArray<NSString *> *)filenames
```

[Source](../../../../macos_app/AstroLabLauncher.m#L281-L285)

## `AstroLabAppDelegate.openDocumentDialog:`

```objectivec
- (void)openDocumentDialog:(id)sender
```

[Source](../../../../macos_app/AstroLabLauncher.m#L287-L297)

## `AstroLabAppDelegate.openInExternalBrowser:`

```objectivec
- (void)openInExternalBrowser:(id)sender
```

[Source](../../../../macos_app/AstroLabLauncher.m#L299-L304)

## `AstroLabAppDelegate.reloadWebView:`

```objectivec
- (void)reloadWebView:(id)sender
```

[Source](../../../../macos_app/AstroLabLauncher.m#L306-L308)

## `AstroLabAppDelegate.webView:runOpenPanelWithParameters:initiatedByFrame:completionHandler:`

```objectivec
- (void)webView:(WKWebView *)webView runOpenPanelWithParameters:(WKOpenPanelParameters *)parameters initiatedByFrame:(WKFrameInfo *)frame completionHandler:(void (^)(NSArray<NSURL *> *URLs))completionHandler
```

[Source](../../../../macos_app/AstroLabLauncher.m#L311-L322)

## `AstroLabAppDelegate.applicationShouldTerminateAfterLastWindowClosed:`

```objectivec
- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)sender
```

[Source](../../../../macos_app/AstroLabLauncher.m#L324-L326)

## `AstroLabAppDelegate.applicationWillTerminate:`

```objectivec
- (void)applicationWillTerminate:(NSNotification *)notification
```

[Source](../../../../macos_app/AstroLabLauncher.m#L328-L332)

## `main`

```objectivec
int main(int argc, const char *argv[])
```

[Source](../../../../macos_app/AstroLabLauncher.m#L336-L373) · [Call site in process_registry_demo.py](../../../../examples/process_registry_demo.py#L69)
