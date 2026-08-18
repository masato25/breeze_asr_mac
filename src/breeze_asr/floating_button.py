import objc
from AppKit import (
    NSWindow, NSPanel, NSWindowStyleMaskBorderless, NSWindowStyleMaskNonactivatingPanel, NSFloatingWindowLevel,
    NSBackingStoreBuffered, NSColor, NSView, NSBezierPath, NSMakeRect,
    NSString, NSFont, NSForegroundColorAttributeName, NSFontAttributeName
)

class FloatingButtonView(NSView):
    def initWithFrame_(self, frame):
        self = objc.super(FloatingButtonView, self).initWithFrame_(frame)
        if self:
            self.controller = None
            self.is_pressed = False
        return self
        
    def acceptsFirstResponder(self):
        return False

    def setController_(self, controller):
        self.controller = controller

    def drawRect_(self, rect):
        from .config import load_config
        cfg = load_config()
        mode = cfg.get("vad_mode", "smart_stop")

        # 1. Draw Gray Background Frame
        bounds = self.bounds()
        framePath = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(bounds, 22, 22)
        NSColor.colorWithCalibratedWhite_alpha_(0.2, 0.85).set()
        framePath.fill()

        NSColor.colorWithCalibratedWhite_alpha_(0.5, 0.8).set()
        framePath.setLineWidth_(1.0)
        framePath.stroke()

        # 2. Draw Red Indicator Button
        buttonRect = NSMakeRect(10, 10, 24, 24)
        if self.is_pressed:
            NSColor.colorWithCalibratedRed_green_blue_alpha_(0.6, 0.0, 0.0, 1.0).set()
        else:
            NSColor.colorWithCalibratedRed_green_blue_alpha_(1.0, 0.2, 0.2, 0.9).set()
        
        buttonPath = NSBezierPath.bezierPathWithOvalInRect_(buttonRect)
        buttonPath.fill()

        # 3. Draw Text
        if mode == "manual":
            text = "手動錄音"
        elif mode == "hands_free":
            text = "全自動感應"
        else:
            text = "智慧錄音"
            
        if hasattr(self, 'custom_text') and self.custom_text:
            text = self.custom_text
            
        ns_text = NSString.stringWithString_(text)
        attrs = {
            NSFontAttributeName: NSFont.systemFontOfSize_weight_(13, 0.2), # 0.2 is medium weight roughly
            NSForegroundColorAttributeName: NSColor.whiteColor()
        }
        
        textRect = NSMakeRect(42, 13, 90, 20)
        ns_text.drawInRect_withAttributes_(textRect, attrs)

    def mouseDown_(self, event):
        self.is_pressed = True
        self.setNeedsDisplay_(True)
        if self.controller:
            from .config import load_config
            cfg = load_config()
            mode = cfg.get("vad_mode", "smart_stop")
            if mode == "manual":
                self.controller.start_recording()
            else:
                self.controller.toggle_recording()

    def mouseUp_(self, event):
        self.is_pressed = False
        self.setNeedsDisplay_(True)
        if self.controller:
            from .config import load_config
            cfg = load_config()
            mode = cfg.get("vad_mode", "smart_stop")
            if mode == "manual":
                self.controller.stop_recording_and_process()

    def setRecordingState_(self, is_recording):
        self.is_pressed = is_recording
        self.performSelectorOnMainThread_withObject_waitUntilDone_("setNeedsDisplay:", True, False)

    def setCustomText_(self, text):
        self.custom_text = text
        self.performSelectorOnMainThread_withObject_waitUntilDone_("setNeedsDisplay:", True, False)

class FloatingPanel(NSPanel):
    def canBecomeKeyWindow(self):
        return False
    
    def canBecomeMainWindow(self):
        return False

class FloatingButtonWindow:
    def __init__(self, app_controller):
        self.app_controller = app_controller
        self.setup_window()

    def setup_window(self):
        # Position it at bottom right or arbitrary
        rect = NSMakeRect(100, 100, 110, 44)
        style_mask = NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel
        self.win = FloatingPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            rect,
            style_mask,
            NSBackingStoreBuffered,
            False
        )
        self.win.setLevel_(NSFloatingWindowLevel)
        self.win.setBackgroundColor_(NSColor.clearColor())
        self.win.setOpaque_(False)
        self.win.setHasShadow_(True)
        self.win.setMovableByWindowBackground_(True)
        
        self.view = FloatingButtonView.alloc().initWithFrame_(rect)
        self.view.setController_(self.app_controller)
        self.win.setContentView_(self.view)
        
        self.win.makeKeyAndOrderFront_(None)

    def show(self):
        self.win.makeKeyAndOrderFront_(None)

    def hide(self):
        self.win.orderOut_(None)

    def update_recording_state(self, is_recording: bool):
        if hasattr(self, 'view') and self.view:
            self.view.setRecordingState_(is_recording)
            if is_recording:
                from .config import load_config
                cfg = load_config()
                vad_mode = cfg.get("vad_mode", "smart_stop")
                if vad_mode == "smart_stop":
                    self.view.setCustomText_("聆聽中...")
                elif vad_mode == "hands_free":
                    self.view.setCustomText_("全自動感應中")
                else:
                    self.view.setCustomText_("錄音中...")
            else:
                self.view.setCustomText_(None)

    def update_transcribing_state(self):
        if hasattr(self, 'view') and self.view:
            self.view.setCustomText_("辨識中...")

    def update_speaking_state(self):
        if hasattr(self, 'view') and self.view:
            self.view.setCustomText_("說話中...")

    def refresh(self):
        if hasattr(self, 'view') and self.view:
            self.view.performSelectorOnMainThread_withObject_waitUntilDone_("setNeedsDisplay:", True, False)
