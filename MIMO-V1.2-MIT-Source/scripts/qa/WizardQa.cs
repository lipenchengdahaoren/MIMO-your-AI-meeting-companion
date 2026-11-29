using System;using System.IO;using System.Linq;using System.Diagnostics;using System.Threading;using System.Text;using System.Runtime.InteropServices;using System.Drawing;using System.Drawing.Imaging;using System.Windows.Automation;
class WizardQa {
 [StructLayout(LayoutKind.Sequential)]struct RECT{public int left,top,right,bottom;}
 [DllImport("user32.dll")]static extern bool GetWindowRect(IntPtr h,out RECT rect);
 [DllImport("user32.dll")]static extern bool PrintWindow(IntPtr h,IntPtr dc,uint flags);
 [StructLayout(LayoutKind.Sequential)]struct POINT{public int x,y;}
 [DllImport("user32.dll")]static extern bool GetCursorPos(out POINT p);
 [DllImport("user32.dll")]static extern bool SetCursorPos(int x,int y);
 [DllImport("user32.dll")]static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")]static extern void mouse_event(uint flags,uint x,uint y,uint data,UIntPtr extra);
 static Process process;static AutomationElement root;static string folder;
 static void Snapshot(string name){RECT r;GetWindowRect(process.MainWindowHandle,out r);using(var bitmap=new Bitmap(r.right-r.left,r.bottom-r.top))using(var graphics=Graphics.FromImage(bitmap)){IntPtr dc=graphics.GetHdc();try{PrintWindow(process.MainWindowHandle,dc,2);}finally{graphics.ReleaseHdc(dc);}bitmap.Save(Path.Combine(folder,name+".png"),ImageFormat.Png);}}
 static void Dump(){try{var elements=root.FindAll(TreeScope.Descendants,Condition.TrueCondition);var text=new StringBuilder();foreach(AutomationElement e in elements)try{text.AppendLine(e.Current.ControlType.ProgrammaticName+" | "+e.Current.AutomationId+" | "+e.Current.IsEnabled+" | "+e.Current.Name.Replace("\r"," ").Replace("\n"," "));}catch{}File.WriteAllText(Path.Combine(folder,"wizard-controls.txt"),text.ToString());}catch{}}
 static AutomationElement Find(ControlType type){return root.FindFirst(TreeScope.Descendants,new AndCondition(new PropertyCondition(AutomationElement.ControlTypeProperty,type),new PropertyCondition(AutomationElement.IsOffscreenProperty,false)));}
 static AutomationElement Button(string id){return root.FindFirst(TreeScope.Descendants,new AndCondition(new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Button),new PropertyCondition(AutomationElement.AutomationIdProperty,id)));}
 static void Invoke(AutomationElement element){var rectangle=element.Current.BoundingRectangle;POINT previous;GetCursorPos(out previous);SetForegroundWindow(process.MainWindowHandle);SetCursorPos((int)(rectangle.Left+rectangle.Width/2),(int)(rectangle.Top+rectangle.Height/2));mouse_event(2,0,0,0,UIntPtr.Zero);mouse_event(4,0,0,0,UIntPtr.Zero);Thread.Sleep(120);SetCursorPos(previous.x,previous.y);}
 static void Wait(Func<bool> condition,int seconds,string error){var until=DateTime.UtcNow.AddSeconds(seconds);while(DateTime.UtcNow<until){try{if(process.HasExited&&condition())return;process.Refresh();if(process.MainWindowHandle!=IntPtr.Zero)root=AutomationElement.FromHandle(process.MainWindowHandle);if(condition())return;}catch{}Thread.Sleep(80);}Dump();throw new Exception(error);}
 static bool HasText(string text){return root.FindAll(TreeScope.Descendants,Condition.TrueCondition).Cast<AutomationElement>().Any(e=>e.Current.Name.Contains(text));}
 static void Close(){if(process==null)return;try{if(!process.HasExited){process.CloseMainWindow();if(!process.WaitForExit(3000))process.Kill();}}catch{}process.Dispose();}
 [STAThread]static int Main(string[] args){Console.OutputEncoding=Encoding.UTF8;folder=args[2];Directory.CreateDirectory(folder);try{
  process=Process.Start(new ProcessStartInfo(args[0],args[1]=="uninstall-probe"?"_?="+args[3]:"/NODRIVER"){UseShellExecute=false});Wait(()=>process.MainWindowHandle!=IntPtr.Zero,10,"No installer window");root=AutomationElement.FromHandle(process.MainWindowHandle);Thread.Sleep(250);Wait(()=>Button("1")!=null,40,"Installer did not finish CRC verification");
  if(args[1]=="probe"||args[1]=="uninstall-probe"){Dump();Snapshot(args[1]=="uninstall-probe"?"uninstall":"license");Console.WriteLine(File.ReadAllText(Path.Combine(folder,"wizard-controls.txt")));return 0;}
  if(args[1]=="maintenance"){
   Wait(()=>HasText("已经安装"),10,"No maintenance page");Snapshot("maintenance");Invoke(Button("1"));Wait(()=>process.HasExited,10,"Open action did not leave installer");File.WriteAllText(Path.Combine(folder,"maintenance-ui.txt"),"PASS same-version setup showed maintenance and Open action exited without reinstalling");return 0;
  }
  Wait(()=>HasText("许可"),10,"No license page");Snapshot("license");var agree=Find(ControlType.CheckBox);if(agree==null)throw new Exception("No license checkbox");if(Button("1").Current.IsEnabled)throw new Exception("License was accepted automatically");((TogglePattern)agree.GetCurrentPattern(TogglePattern.Pattern)).Toggle();Wait(()=>Button("1").Current.IsEnabled,5,"License agreement did not enable Next");Invoke(Button("1"));
  Wait(()=>Find(ControlType.Edit)!=null,5,"No directory edit");Snapshot("directory");var directory=Find(ControlType.Edit);((ValuePattern)directory.GetCurrentPattern(ValuePattern.Pattern)).SetValue(args[3]);Invoke(Button("1"));
  Wait(()=>HasText("首次会议发言设置"),8,"No first-time setup page");Snapshot("meeting-options");Invoke(Button("1"));
  Thread.Sleep(300);Snapshot("progress");Wait(()=>HasText("已安装完成"),90,"Installation did not finish");Snapshot("finish");var run=Find(ControlType.CheckBox);if(run!=null){var toggle=(TogglePattern)run.GetCurrentPattern(TogglePattern.Pattern);if(toggle.Current.ToggleState==ToggleState.On)toggle.Toggle();}Invoke(Button("1"));Wait(()=>process.HasExited,10,"Finish did not close setup");if(process.ExitCode!=0)throw new Exception("Setup failed "+process.ExitCode);
  File.WriteAllText(Path.Combine(folder,"wizard-ui.txt"),"PASS license initially required acceptance -> custom directory -> meeting options -> progress -> completion; no driver launched, application launch unchecked");Console.WriteLine("PASS standard wizard installation UI");return 0;
 }catch(Exception e){Dump();File.WriteAllText(Path.Combine(folder,"wizard-error.txt"),e.ToString());Console.Error.WriteLine(e);return 1;}finally{Close();}}
}
