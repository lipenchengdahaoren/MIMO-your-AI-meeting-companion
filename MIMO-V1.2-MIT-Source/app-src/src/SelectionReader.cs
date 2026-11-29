using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Automation.Text;
using System.Windows.Controls;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Threading;

namespace Mimo {
// Only UI Automation's selected text is inspected. No clipboard polling, key logging or draft synthesis.
public sealed class SelectionReader : IDisposable {
 readonly Window owner;readonly Func<bool> enabled,meeting,busy,paused;readonly Action<string> speak;readonly Action toggle,stop;
 readonly HookProc mouseProc;IntPtr hook;HwndSource source;Window bar;Button read;TextBlock route;string selected="";int generation,reading;bool disposed,started,hotkey;
 Point down,lastUpPoint;long lastUp;bool requested;DispatcherTimer expiry,pulse;const int HotkeyId=0x4D49;const int ClipboardHotkeyId=0x4D50;
 public SelectionReader(Window owner,Func<bool> enabled,Func<bool> meeting,Func<bool> busy,Func<bool> paused,Action<string> speak,Action toggle,Action stop){this.owner=owner;this.enabled=enabled;this.meeting=meeting;this.busy=busy;this.paused=paused;this.speak=speak;this.toggle=toggle;this.stop=stop;mouseProc=Mouse;}
 public void Start(){if(disposed||started)return;started=true;source=HwndSource.FromHwnd(new WindowInteropHelper(owner).Handle);if(source!=null){source.AddHook(Messages);hotkey=RegisterHotKey(source.Handle,HotkeyId,0x4000|0x2|0x1,0x52);}RegisterHotKey(source.Handle,ClipboardHotkeyId,0x4000|0x2|0x1|0x4,0x52);hook=SetWindowsHookEx(14,mouseProc,GetModuleHandle(null),0);}
 public void Refresh(){if(!enabled())Hide();}
 IntPtr Messages(IntPtr hwnd,int msg,IntPtr w,IntPtr l,ref bool handled){if(msg==0x312&&w.ToInt32()==ClipboardHotkeyId&&enabled()){POINT cp;GetCursorPos(out cp);try{if(Clipboard.ContainsText()){string t=Clipboard.GetText();if(t.Length>0&&t.Length<=4000)Show(t,new Point(cp.x,cp.y));}}catch{}handled=true;}if(msg==0x312&&w.ToInt32()==HotkeyId&&enabled()){POINT p;GetCursorPos(out p);Point point=new Point(p.x,p.y);Request(point);var fallback=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(450)};fallback.Tick+=(a,b)=>{fallback.Stop();if(bar==null)CopyFallback(point);};fallback.Start();handled=true;}return IntPtr.Zero;}
 IntPtr Mouse(int code,IntPtr w,IntPtr l){
  try{if(code>=0&&!disposed&&enabled()){
   int msg=w.ToInt32();var info=(MOUSE)Marshal.PtrToStructure(l,typeof(MOUSE));var point=new Point(info.point.x,info.point.y);
   if(msg==0x201){down=point;if(!OverBar(point)){generation++;owner.Dispatcher.BeginInvoke(new Action(Hide));}}
   else if(msg==0x202&&!OverBar(point)){long now=Stopwatch.GetTimestamp();bool doubleClick=lastUp!=0&&(now-lastUp)/(double)Stopwatch.Frequency<.45&&(point-lastUpPoint).Length<6;lastUp=now;lastUpPoint=point;if((point-down).Length>4||doubleClick)owner.Dispatcher.BeginInvoke(new Action(()=>Request(point)));}
  }}catch{}
  return CallNextHookEx(hook,code,w,l);
 }
 bool OverBar(Point screen){if(bar==null||!bar.IsVisible)return false;var a=bar.PointToScreen(new Point(0,0));var b=bar.PointToScreen(new Point(bar.ActualWidth,bar.ActualHeight));return new Rect(a,b).Contains(screen);}
 void Request(Point point){if(disposed||!enabled()||Interlocked.CompareExchange(ref reading,1,0)!=0)return;int version=++generation;IntPtr foreground=GetForegroundWindow();
  ThreadPool.QueueUserWorkItem(_=>{string text="";try{text=ReadSelection(point,foreground);}catch{}finally{Interlocked.Exchange(ref reading,0);}if(disposed||string.IsNullOrWhiteSpace(text))return;owner.Dispatcher.BeginInvoke(new Action(()=>{if(!disposed&&enabled()&&version==generation&&foreground==GetForegroundWindow())Show(text,point);}));});
 }
 public static string ReadSelection(Point point,IntPtr foreground){
  uint pid;GetWindowThreadProcessId(foreground,out pid);AutomationElement[] candidates={AutomationElement.FocusedElement,AutomationElement.FromPoint(point)};
  foreach(var candidate in candidates){AutomationElement element=candidate;for(int i=0;element!=null&&i<7;i++){
   if(element.Current.IsPassword)return "";if(element.Current.ProcessId!=(int)pid)break;
   object pattern;if(element.TryGetCurrentPattern(TextPattern.Pattern,out pattern)){var selection=((TextPattern)pattern).GetSelection();foreach(var range in selection){string text=range.GetText(4001);if(!string.IsNullOrWhiteSpace(text)&&text.Length<=4000)return text.Trim();}}
   element=TreeWalker.ControlViewWalker.GetParent(element);
  }}return "";
 }

 void CopyFallback(Point point){
  if(disposed||!enabled())return;IntPtr foreground=GetForegroundWindow();uint pid;GetWindowThreadProcessId(foreground,out pid);string name="";try{name=Process.GetProcessById((int)pid).ProcessName.ToLowerInvariant();}catch{return;}
  if(!(name.Contains("wechat")||name.Contains("weixin")||name=="powerpnt"||name=="wxwork"))return;
  object prior=null;try{prior=Clipboard.GetDataObject();}catch{return;}uint sequence=GetClipboardSequenceNumber();int attempts=0;
  // Explicit shortcut only; never synthesize Copy during mouse selection.
  var keys=new[]{new INPUT{type=1,u=new KEYUNION{key=new KEYINPUT{vk=0x11}}},new INPUT{type=1,u=new KEYUNION{key=new KEYINPUT{vk=0x43}}},new INPUT{type=1,u=new KEYUNION{key=new KEYINPUT{vk=0x43,flags=2}}},new INPUT{type=1,u=new KEYUNION{key=new KEYINPUT{vk=0x11,flags=2}}}};
  if(SendInput((uint)keys.Length,keys,Marshal.SizeOf(typeof(INPUT)))!=keys.Length)return;
  var poll=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(80)};poll.Tick+=(a,b)=>{if(++attempts>10||foreground!=GetForegroundWindow()||disposed){poll.Stop();return;}if(GetClipboardSequenceNumber()==sequence)return;poll.Stop();try{uint copied=GetClipboardSequenceNumber();string text=Clipboard.ContainsText()?Clipboard.GetText():"";if(GetClipboardSequenceNumber()==copied){if(prior!=null)Clipboard.SetDataObject(prior,true);else Clipboard.Clear();}if(text.Length>0&&text.Length<=4000)Show(text,point);}catch{}};poll.Start();
 }
 [StructLayout(LayoutKind.Sequential)]struct INPUT{public uint type;public KEYUNION u;}
 [StructLayout(LayoutKind.Explicit,Size=32)]struct KEYUNION{[FieldOffset(0)]public KEYINPUT key;}
 [StructLayout(LayoutKind.Sequential)]struct KEYINPUT{public ushort vk,scan;public uint flags,time;public UIntPtr extra;}
 [DllImport("user32.dll")]static extern uint SendInput(uint count,INPUT[] inputs,int size);
 [DllImport("user32.dll")]static extern uint GetClipboardSequenceNumber();
 public void Show(string text,Point screen){
  Hide();requested=false;selected=text;bar=new Window{Title="MIMO · 划词朗读",Icon=owner.Icon,WindowStyle=WindowStyle.None,ResizeMode=ResizeMode.NoResize,SizeToContent=SizeToContent.WidthAndHeight,AllowsTransparency=true,Background=Brushes.Transparent,Topmost=true,ShowInTaskbar=false,ShowActivated=false,FontFamily=owner.FontFamily,FontSize=13};
  bar.SourceInitialized+=(a,b)=>{CapturePrivacy.Exclude(bar);IntPtr hwnd=new WindowInteropHelper(bar).Handle;SetWindowLongPtr(hwnd,-20,new IntPtr(GetWindowLongPtr(hwnd,-20).ToInt64()|0x08000000|0x80));HwndSource.FromHwnd(hwnd).AddHook(NoActivate);};
  var border=new Border{Background=new SolidColorBrush(Color.FromRgb(255,252,248)),BorderBrush=new SolidColorBrush(Color.FromRgb(229,220,211)),BorderThickness=new Thickness(1),CornerRadius=new CornerRadius(12),Padding=new Thickness(12,9,8,9)};bar.Content=border;var row=new StackPanel{Orientation=Orientation.Horizontal};border.Child=row;
  var name=new StackPanel{Margin=new Thickness(0,0,12,0),VerticalAlignment=VerticalAlignment.Center};name.Children.Add(new TextBlock{Text="MIMO · 划词朗读",FontWeight=FontWeights.SemiBold,Foreground=new SolidColorBrush(Color.FromRgb(48,43,39))});route=new TextBlock{FontSize=11,Foreground=new SolidColorBrush(Color.FromRgb(129,114,103)),Margin=new Thickness(0,3,0,0)};name.Children.Add(route);row.Children.Add(name);
  read=new Button{Content="▶ 朗读",Focusable=false,Style=(Style)owner.Resources["Primary"],Padding=new Thickness(14,8,14,8),Margin=new Thickness(0,0,6,0)};read.Click+=(a,b)=>{if(requested&&busy())toggle();else{bool queued=busy();speak(selected);requested=true;if(queued)Hide();else expiry.Stop();}};row.Children.Add(read);
  var end=new Button{Content="×",Focusable=false,ToolTip="关闭；本次朗读中点击可停止",Style=(Style)owner.Resources[typeof(Button)],Padding=new Thickness(10,8,10,8),Margin=new Thickness(0)};end.Click+=(a,b)=>{if(requested&&busy())stop();Hide();};row.Children.Add(end);
  bar.Show();var transform=PresentationSource.FromVisual(bar).CompositionTarget.TransformFromDevice;Point logical=transform.Transform(screen);Rect area=SystemParameters.VirtualScreenWidth>0?new Rect(SystemParameters.VirtualScreenLeft,SystemParameters.VirtualScreenTop,SystemParameters.VirtualScreenWidth,SystemParameters.VirtualScreenHeight):SystemParameters.WorkArea;
  bar.Left=Math.Max(area.Left,Math.Min(logical.X,area.Right-bar.ActualWidth-12));bar.Top=Math.Max(area.Top,Math.Min(logical.Y+16,area.Bottom-bar.ActualHeight-12));
  expiry=new DispatcherTimer{Interval=TimeSpan.FromSeconds(12)};expiry.Tick+=(a,b)=>{if(bar!=null&&!bar.IsMouseOver&&!busy())Hide();};expiry.Start();pulse=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(160)};pulse.Tick+=(a,b)=>Update();pulse.Start();Update();
 }
 void Update(){if(bar==null)return;route.Text=meeting()?"会议发言 · 使用当前音色":"本机试听 · 对方听不到";read.Content=busy()?(requested?(paused()?"▶ 继续":"Ⅱ 暂停"):"＋ 加入发言"):"▶ 朗读";if(requested&&!busy())expiry.Start();}
 static IntPtr NoActivate(IntPtr hwnd,int msg,IntPtr w,IntPtr l,ref bool handled){if(msg==0x21){handled=true;return new IntPtr(3);}return IntPtr.Zero;}
 public Window Toolbar{get{return bar;}}
 public bool MouseHookReady{get{return hook!=IntPtr.Zero;}}
 public void Hide(){generation++;if(expiry!=null)expiry.Stop();if(pulse!=null)pulse.Stop();if(bar!=null)bar.Close();bar=null;selected="";}
 public void Dispose(){disposed=true;Hide();if(hook!=IntPtr.Zero)UnhookWindowsHookEx(hook);if(source!=null){if(hotkey)UnregisterHotKey(source.Handle,HotkeyId);UnregisterHotKey(source.Handle,ClipboardHotkeyId);source.RemoveHook(Messages);}}
 delegate IntPtr HookProc(int n,IntPtr w,IntPtr l);
 [StructLayout(LayoutKind.Sequential)]struct POINT{public int x,y;}
 [StructLayout(LayoutKind.Sequential)]struct MOUSE{public POINT point;public uint mouseData,flags,time;public UIntPtr extra;}
 [DllImport("user32.dll")]static extern IntPtr SetWindowsHookEx(int id,HookProc proc,IntPtr module,uint thread);
 [DllImport("user32.dll")]static extern bool UnhookWindowsHookEx(IntPtr h);
 [DllImport("user32.dll")]static extern IntPtr CallNextHookEx(IntPtr h,int code,IntPtr w,IntPtr l);
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode)]static extern IntPtr GetModuleHandle(string name);
 [DllImport("user32.dll")]static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")]static extern uint GetWindowThreadProcessId(IntPtr h,out uint pid);
 [DllImport("user32.dll")]static extern bool GetCursorPos(out POINT point);
 [DllImport("user32.dll")]static extern bool RegisterHotKey(IntPtr h,int id,uint modifiers,uint key);
 [DllImport("user32.dll")]static extern bool UnregisterHotKey(IntPtr h,int id);
 [DllImport("user32.dll",EntryPoint="GetWindowLongPtrW")]static extern IntPtr GetWindowLongPtr(IntPtr h,int index);
 [DllImport("user32.dll",EntryPoint="SetWindowLongPtrW")]static extern IntPtr SetWindowLongPtr(IntPtr h,int index,IntPtr value);
}
}
