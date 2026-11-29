using System;using System.IO;using System.Diagnostics;using System.Threading;using System.Text;using System.Runtime.InteropServices;
class NativeQa {
 [DllImport("user32.dll")]static extern IntPtr SendMessage(IntPtr h,int msg,IntPtr w,IntPtr l);
 static void Wait(Func<bool> done,int seconds,string message){var until=DateTime.UtcNow.AddSeconds(seconds);while(DateTime.UtcNow<until){if(done())return;Thread.Sleep(100);}throw new Exception(message);}
 [STAThread]static int Main(string[] args){Console.OutputEncoding=Encoding.UTF8;Process first=null;try{
  string exe=Path.Combine(args[0],"MIMO.exe");var version=FileVersionInfo.GetVersionInfo(exe);if(version.ProductName!="MIMO"||version.CompanyName!="MIMO 项目组"||version.ProductVersion!="V1.0"||version.FileVersion!="1.0.0.0"||!version.LegalCopyright.Contains("2026"))throw new Exception("Version fields failed");
  first=Process.Start(new ProcessStartInfo(exe,"--qa-launch"){UseShellExecute=false});Wait(()=>{first.Refresh();return first.MainWindowHandle!=IntPtr.Zero;},15,"No app window");Thread.Sleep(600);first.Refresh();if(first.MainWindowTitle.Contains("安装"))throw new Exception("Opening app showed installer");
  IntPtr icon=SendMessage(first.MainWindowHandle,0x7F,new IntPtr(1),IntPtr.Zero);if(icon==IntPtr.Zero)throw new Exception("No native large window icon");
  using(var second=Process.Start(new ProcessStartInfo(exe,"--qa-launch"){UseShellExecute=false})){if(!second.WaitForExit(8000)||second.ExitCode!=0)throw new Exception("Second launch did not return to existing instance");}if(first.HasExited)throw new Exception("Existing application instance was lost");
  first.CloseMainWindow();if(!first.WaitForExit(12000)||first.ExitCode!=0)throw new Exception("App did not close cleanly");
  string data=Path.Combine(args[1],"data-cleanup-fixture");Directory.CreateDirectory(Path.Combine(data,"voice"));File.WriteAllText(Path.Combine(data,"voice","own.wav"),"synthetic fixture");File.WriteAllText(Path.Combine(data,"api-key.dat"),"dummy, no real key");Mimo.ReleaseSupport.RemoveOwnedData(data,data);if(Directory.Exists(data))throw new Exception("Owned data cleanup failed");
  string report="PASS MIMO product/publisher/V1.0/copyright metadata; native window icon; app startup without installer; repeated launch reused original instance; clean close; bounded personal-data deletion (synthetic fixture only).";File.WriteAllText(Path.Combine(args[1],"native-release-results.txt"),report);Console.WriteLine(report);return 0;
 }catch(Exception e){Console.Error.WriteLine(e);return 1;}finally{if(first!=null){try{if(!first.HasExited){first.CloseMainWindow();if(!first.WaitForExit(3000))first.Kill();}}catch{}first.Dispose();}}}
}
