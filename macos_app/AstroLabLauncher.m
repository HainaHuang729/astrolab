// Native Apple Silicon Cocoa + WKWebView Desktop Launcher for AstroLab v10.0
// Compiles to a genuine signed arm64 Mach-O binary:
//   clang -arch arm64 -O2 -fobjc-arc -framework Cocoa -framework WebKit macos_app/AstroLabLauncher.m -o Contents/MacOS/AstroLab

#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>
#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

static int findFreeLocalPort(void) {
    for (int preferred = 8766; preferred < 8790; preferred++) {
        int fd = socket(AF_INET, SOCK_STREAM, 0);
        if (fd < 0) continue;
        int yes = 1;
        setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof(yes));
        struct sockaddr_in addr;
        memset(&addr, 0, sizeof(addr));
        addr.sin_family = AF_INET;
        addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        addr.sin_port = htons((uint16_t)preferred);
        if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) == 0) {
            close(fd);
            return preferred;
        }
        close(fd);
    }
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = 0;
    bind(fd, (struct sockaddr *)&addr, sizeof(addr));
    socklen_t len = sizeof(addr);
    getsockname(fd, (struct sockaddr *)&addr, &len);
    int p = ntohs(addr.sin_port);
    close(fd);
    return p > 0 ? p : 8766;
}

static NSString *resolvePythonExecutable(NSString *resDir, NSMutableDictionary<NSString *, NSString *> *envOut) {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSString *appRoot = [resDir stringByAppendingPathComponent:@"app"];
    NSString *bundledRtHome = [resDir stringByAppendingPathComponent:@"python_runtime"];
    NSString *bundledRtPy = [bundledRtHome stringByAppendingPathComponent:@"bin/python3"];
    NSString *bundledSite = [bundledRtHome stringByAppendingPathComponent:@"lib/python3.12/site-packages"];

    envOut[@"PYTHONDONTWRITEBYTECODE"] = @"1";
    envOut[@"PYTHONNOUSERSITE"] = @"1";
    NSString *numbaCache = [NSTemporaryDirectory() stringByAppendingPathComponent:@"astrolab_numba_cache"];
    [fm createDirectoryAtPath:numbaCache withIntermediateDirectories:YES attributes:nil error:nil];
    envOut[@"NUMBA_CACHE_DIR"] = numbaCache;

    // 1. Embedded self-contained runtime inside Contents/Resources/python_runtime
    if ([fm isExecutableFileAtPath:bundledRtPy] && [fm fileExistsAtPath:[bundledRtHome stringByAppendingPathComponent:@"lib/python3.12"]]) {
        envOut[@"PYTHONHOME"] = bundledRtHome;
        envOut[@"PYTHONPATH"] = [fm fileExistsAtPath:bundledSite]
            ? [NSString stringWithFormat:@"%@:%@", appRoot, bundledSite]
            : appRoot;
        return bundledRtPy;
    }

    // 2. Fallback to developer .venv if running lightweight dev bundle
    NSString *venvHintFile = [resDir stringByAppendingPathComponent:@"venv_python_path.txt"];
    if ([fm fileExistsAtPath:venvHintFile]) {
        NSString *hint = [[NSString stringWithContentsOfFile:venvHintFile encoding:NSUTF8StringEncoding error:nil]
            stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceAndNewlineCharacterSet]];
        if (hint.length > 0 && [fm isExecutableFileAtPath:hint]) {
            envOut[@"PYTHONPATH"] = appRoot;
            return hint;
        }
    }

    // 3. Fallback to system / Homebrew / Conda Python 3
    NSArray<NSString *> *candidates = @[
        @"/opt/homebrew/Caskroom/miniconda/base/bin/python3",
        @"/opt/homebrew/bin/python3.12",
        @"/opt/homebrew/bin/python3",
        @"/usr/local/bin/python3",
        @"/usr/bin/python3"
    ];
    for (NSString *cand in candidates) {
        if ([fm isExecutableFileAtPath:cand]) {
            envOut[@"PYTHONPATH"] = [fm fileExistsAtPath:bundledSite]
                ? [NSString stringWithFormat:@"%@:%@", appRoot, bundledSite]
                : appRoot;
            return cand;
        }
    }
    envOut[@"PYTHONPATH"] = appRoot;
    return @"/usr/bin/python3";
}

@interface AstroLabAppDelegate : NSObject <NSApplicationDelegate, WKUIDelegate, WKNavigationDelegate>
@property(strong) NSWindow *window;
@property(strong) WKWebView *webView;
@property(strong) NSTextField *statusLabel;
@property(strong) NSTask *serverTask;
@property(assign) int serverPort;
@property(assign) BOOL serverReady;
@property(strong) NSMutableArray<NSString *> *pendingFiles;
@end

@implementation AstroLabAppDelegate

- (instancetype)init {
    if ((self = [super init])) {
        _pendingFiles = [NSMutableArray array];
    }
    return self;
}

- (void)setupMenus {
    NSMenu *menubar = [[NSMenu alloc] init];
    NSMenuItem *appMenuItem = [[NSMenuItem alloc] init];
    [menubar addItem:appMenuItem];

    NSMenu *appMenu = [[NSMenu alloc] init];
    [appMenu addItemWithTitle:@"在系统浏览器中打开工作台" action:@selector(openInExternalBrowser:) keyEquivalent:@"b"];
    [appMenu addItem:[NSMenuItem separatorItem]];
    [appMenu addItemWithTitle:@"退出 AstroLab" action:@selector(terminate:) keyEquivalent:@"q"];
    [appMenuItem setSubmenu:appMenu];

    NSMenuItem *fileMenuItem = [[NSMenuItem alloc] init];
    [menubar addItem:fileMenuItem];
    NSMenu *fileMenu = [[NSMenu alloc] initWithTitle:@"文件"];
    [fileMenu addItemWithTitle:@"打开天文图像 / RAW…" action:@selector(openDocumentDialog:) keyEquivalent:@"o"];
    [fileMenu addItemWithTitle:@"重新加载界面" action:@selector(reloadWebView:) keyEquivalent:@"r"];
    [fileMenuItem setSubmenu:fileMenu];

    NSMenuItem *editMenuItem = [[NSMenuItem alloc] init];
    [menubar addItem:editMenuItem];
    NSMenu *editMenu = [[NSMenu alloc] initWithTitle:@"编辑"];
    [editMenu addItemWithTitle:@"撤销" action:@selector(undo:) keyEquivalent:@"z"];
    [editMenu addItemWithTitle:@"剪切" action:@selector(cut:) keyEquivalent:@"x"];
    [editMenu addItemWithTitle:@"拷贝" action:@selector(copy:) keyEquivalent:@"c"];
    [editMenu addItemWithTitle:@"粘贴" action:@selector(paste:) keyEquivalent:@"v"];
    [editMenu addItemWithTitle:@"全选" action:@selector(selectAll:) keyEquivalent:@"a"];
    [editMenuItem setSubmenu:editMenu];

    [NSApp setMainMenu:menubar];
}

- (void)applicationDidFinishLaunching:(NSNotification *)notification {
    [self setupMenus];

    NSRect frame = NSMakeRect(0, 0, 1440, 900);
    NSUInteger style = NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskMiniaturizable | NSWindowStyleMaskResizable;
    self.window = [[NSWindow alloc] initWithContentRect:frame styleMask:style backing:NSBackingStoreBuffered defer:NO];
    self.window.title = @"AstroLab Studio v10.0 — 32-bit Apple Silicon Darkroom";
    self.window.minSize = NSMakeSize(1280, 800);
    self.window.appearance = [NSAppearance appearanceNamed:NSAppearanceNameDarkAqua];
    self.window.backgroundColor = [NSColor colorWithSRGBRed:0.055 green:0.063 blue:0.082 alpha:1.0];
    [self.window center];

    WKWebViewConfiguration *cfg = [[WKWebViewConfiguration alloc] init];
    [cfg.preferences setValue:@YES forKey:@"developerExtrasEnabled"];
    self.webView = [[WKWebView alloc] initWithFrame:self.window.contentView.bounds configuration:cfg];
    self.webView.autoresizingMask = NSViewWidthSizable | NSViewHeightSizable;
    self.webView.UIDelegate = self;
    self.webView.navigationDelegate = self;
    [self.webView setValue:@NO forKey:@"drawsBackground"];
    [self.window.contentView addSubview:self.webView];

    self.statusLabel = [NSTextField labelWithString:@"正在启动 AstroLab 10.0 (Apple Silicon 32-bit 浮点暗房引擎)…"];
    self.statusLabel.textColor = [NSColor colorWithSRGBRed:0.91 green:0.71 blue:0.30 alpha:1.0];
    self.statusLabel.font = [NSFont systemFontOfSize:15 weight:NSFontWeightMedium];
    self.statusLabel.alignment = NSTextAlignmentCenter;
    self.statusLabel.frame = NSMakeRect(200, 430, 1040, 36);
    self.statusLabel.autoresizingMask = NSViewMinXMargin | NSViewMaxXMargin | NSViewMinYMargin | NSViewMaxYMargin;
    [self.window.contentView addSubview:self.statusLabel];

    [self.window makeKeyAndOrderFront:nil];
    [NSApp activateIgnoringOtherApps:YES];

    [self startBackendServer];
}

- (void)startBackendServer {
    self.serverPort = findFreeLocalPort();
    NSString *resDir = [[NSBundle mainBundle] resourcePath];
    NSString *appRoot = [resDir stringByAppendingPathComponent:@"app"];
    NSString *entryPy = [appRoot stringByAppendingPathComponent:@"macos_app/astro_app_entry.py"];

    NSString *appSupport = [[NSSearchPathForDirectoriesInDomains(NSApplicationSupportDirectory, NSUserDomainMask, YES) firstObject]
        stringByAppendingPathComponent:@"AstroLab"];
    NSString *logDir = [[NSSearchPathForDirectoriesInDomains(NSLibraryDirectory, NSUserDomainMask, YES) firstObject]
        stringByAppendingPathComponent:@"Logs/AstroLab"];
    NSFileManager *fm = [NSFileManager defaultManager];
    [fm createDirectoryAtPath:appSupport withIntermediateDirectories:YES attributes:nil error:nil];
    [fm createDirectoryAtPath:logDir withIntermediateDirectories:YES attributes:nil error:nil];

    NSMutableDictionary<NSString *, NSString *> *env = [NSMutableDictionary dictionaryWithDictionary:[[NSProcessInfo processInfo] environment]];
    NSString *pyExec = resolvePythonExecutable(resDir, env);
    env[@"ASTROLAB_USER_DATA_DIR"] = appSupport;
    env[@"ASTROLAB_SWAP_DIR"] = [NSTemporaryDirectory() stringByAppendingPathComponent:@"astrolab_mmap_swap"];
    [env removeObjectForKey:@"VIRTUAL_ENV"];

    NSString *logPath = [logDir stringByAppendingPathComponent:@"server.log"];
    [@"" writeToFile:logPath atomically:YES encoding:NSUTF8StringEncoding error:nil];
    NSFileHandle *logHandle = [NSFileHandle fileHandleForWritingAtPath:logPath];

    NSTask *task = [[NSTask alloc] init];
    task.executableURL = [NSURL fileURLWithPath:pyExec];
    task.currentDirectoryURL = [NSURL fileURLWithPath:appSupport];
    task.environment = env;
    task.arguments = @[ entryPy, @"--server-only", @"--port", [NSString stringWithFormat:@"%d", self.serverPort] ];
    if (logHandle) {
        task.standardOutput = logHandle;
        task.standardError = logHandle;
    }

    NSError *launchErr = nil;
    if (![task launchAndReturnError:&launchErr]) {
        self.statusLabel.stringValue = [NSString stringWithFormat:@"启动后端失败: %@", launchErr.localizedDescription];
        return;
    }
    self.serverTask = task;
    [self pollBackendHealthWithAttempt:0 logPath:logPath];
}

- (void)pollBackendHealthWithAttempt:(int)attempt logPath:(NSString *)logPath {
    if (self.serverTask && !self.serverTask.isRunning) {
        NSString *errLog = [NSString stringWithContentsOfFile:logPath encoding:NSUTF8StringEncoding error:nil] ?: @"未知错误";
        if (errLog.length > 500) errLog = [errLog substringFromIndex:errLog.length - 500];
        self.statusLabel.stringValue = [NSString stringWithFormat:@"引擎退出，日志摘要:\n%@", errLog];
        return;
    }

    NSURL *healthURL = [NSURL URLWithString:[NSString stringWithFormat:@"http://127.0.0.1:%d/api/health", self.serverPort]];
    NSURLSessionDataTask *probe = [[NSURLSession sharedSession]
          dataTaskWithURL:healthURL
        completionHandler:^(NSData *data, NSURLResponse *resp, NSError *err) {
            NSHTTPURLResponse *http = (NSHTTPURLResponse *)resp;
            if (!err && http.statusCode == 200) {
                dispatch_async(dispatch_get_main_queue(), ^{
                    self.serverReady = YES;
                    [self.statusLabel removeFromSuperview];
                    NSURL *studioURL = [NSURL URLWithString:[NSString stringWithFormat:@"http://127.0.0.1:%d/", self.serverPort]];
                    [self.webView loadRequest:[NSURLRequest requestWithURL:studioURL]];
                    [self flushPendingOpenFiles];
                });
            } else if (attempt < 80) {
                dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(100 * NSEC_PER_MSEC)), dispatch_get_main_queue(), ^{
                    [self pollBackendHealthWithAttempt:attempt + 1 logPath:logPath];
                });
            } else {
                dispatch_async(dispatch_get_main_queue(), ^{
                    self.statusLabel.stringValue = @"等待本地服务超时，请查看 ~/Library/Logs/AstroLab/server.log";
                });
            }
        }];
    [probe resume];
}

- (void)postOpenLocalFile:(NSString *)filePath {
    NSURL *apiURL = [NSURL URLWithString:[NSString stringWithFormat:@"http://127.0.0.1:%d/api/documents/open-local", self.serverPort]];
    NSMutableURLRequest *req = [NSMutableURLRequest requestWithURL:apiURL];
    req.HTTPMethod = @"POST";
    [req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
    NSData *body = [NSJSONSerialization dataWithJSONObject:@{@"path": filePath} options:0 error:nil];
    req.HTTPBody = body;
    [[[NSURLSession sharedSession] dataTaskWithRequest:req completionHandler:^(NSData *d, NSURLResponse *r, NSError *e) {
        dispatch_async(dispatch_get_main_queue(), ^{
            [self.webView reload];
        });
    }] resume];
}

- (void)flushPendingOpenFiles {
    if (!self.serverReady || self.pendingFiles.count == 0) return;
    NSArray<NSString *> *items = [self.pendingFiles copy];
    [self.pendingFiles removeAllObjects];
    for (NSString *fp in items) {
        [self postOpenLocalFile:fp];
    }
}

- (void)application:(NSApplication *)sender openFiles:(NSArray<NSString *> *)filenames {
    [self.pendingFiles addObjectsFromArray:filenames];
    [self flushPendingOpenFiles];
    [sender replyToOpenOrPrint:NSApplicationDelegateReplySuccess];
}

- (void)openDocumentDialog:(id)sender {
    NSOpenPanel *panel = [NSOpenPanel openPanel];
    panel.canChooseFiles = YES;
    panel.canChooseDirectories = NO;
    panel.allowsMultipleSelection = YES;
    if ([panel runModal] == NSModalResponseOK) {
        for (NSURL *u in panel.URLs) {
            if (u.isFileURL) [self postOpenLocalFile:u.path];
        }
    }
}

- (void)openInExternalBrowser:(id)sender {
    if (self.serverPort > 0) {
        NSURL *u = [NSURL URLWithString:[NSString stringWithFormat:@"http://127.0.0.1:%d/", self.serverPort]];
        [[NSWorkspace sharedWorkspace] openURL:u];
    }
}

- (void)reloadWebView:(id)sender {
    [self.webView reload];
}

// Native WKUIDelegate support for <input type="file"> inside WebGL2 Studio!
- (void)webView:(WKWebView *)webView
    runOpenPanelWithParameters:(WKOpenPanelParameters *)parameters
              initiatedByFrame:(WKFrameInfo *)frame
             completionHandler:(void (^)(NSArray<NSURL *> *URLs))completionHandler {
    NSOpenPanel *panel = [NSOpenPanel openPanel];
    panel.canChooseFiles = YES;
    panel.canChooseDirectories = parameters.allowsDirectories;
    panel.allowsMultipleSelection = parameters.allowsMultipleSelection;
    [panel beginSheetModalForWindow:self.window completionHandler:^(NSModalResponse result) {
        completionHandler(result == NSModalResponseOK ? panel.URLs : nil);
    }];
}

- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)sender {
    return YES;
}

- (void)applicationWillTerminate:(NSNotification *)notification {
    if (self.serverTask && self.serverTask.isRunning) {
        [self.serverTask terminate];
    }
}

@end

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        // Support direct CLI smoke test (`AstroLab --clean-smoke-test`)
        for (int i = 1; i < argc; i++) {
            if (strcmp(argv[i], "--clean-smoke-test") == 0 || strcmp(argv[i], "--help") == 0) {
                NSString *exePath = [[NSString stringWithUTF8String:argv[0]] stringByResolvingSymlinksInPath];
                NSString *contentsDir = [[exePath stringByDeletingLastPathComponent] stringByDeletingLastPathComponent];
                NSString *resDir = [contentsDir stringByAppendingPathComponent:@"Resources"];
                NSString *entryPy = [resDir stringByAppendingPathComponent:@"app/macos_app/astro_app_entry.py"];

                NSMutableDictionary<NSString *, NSString *> *env =
                    [NSMutableDictionary dictionaryWithDictionary:[[NSProcessInfo processInfo] environment]];
                NSString *pyExec = resolvePythonExecutable(resDir, env);
                for (NSString *k in env) {
                    setenv(k.UTF8String, env[k].UTF8String, 1);
                }

                char **newArgv = calloc((size_t)(argc + 2), sizeof(char *));
                newArgv[0] = strdup(pyExec.UTF8String);
                newArgv[1] = strdup(entryPy.UTF8String);
                for (int j = 1; j < argc; j++) {
                    newArgv[j + 1] = (char *)argv[j];
                }
                newArgv[argc + 1] = NULL;
                execv(pyExec.UTF8String, newArgv);
                perror("execv python3 failed");
                return 1;
            }
        }

        NSApplication *app = [NSApplication sharedApplication];
        [app setActivationPolicy:NSApplicationActivationPolicyRegular];
        AstroLabAppDelegate *delegate = [[AstroLabAppDelegate alloc] init];
        app.delegate = delegate;
        [app run];
        return 0;
    }
}
