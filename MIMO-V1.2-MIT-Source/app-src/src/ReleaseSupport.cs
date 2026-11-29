using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading;
using Microsoft.Win32;

namespace Mimo {
public static class ReleaseSupport {
 static Mutex instance;
 [DllImport("user32.dll")]static extern bool ShowWindow(IntPtr hwnd,int command);
 [DllImport("user32.dll")]static extern bool SetForegroundWindow(IntPtr hwnd);
 public static bool Enter(string[] args){
  if(args.Any(a=>a.StartsWith("--qa")&&a!="--qa-launch"))return true;
  bool created;instance=new Mutex(false,"Local\\MIMO.Desktop.Running"+(args.Contains("--qa-launch")?".QA":""),out created);
  if(created)return true;
  foreach(var process in Process.GetProcessesByName("MIMO"))try{if(process.Id!=Process.GetCurrentProcess().Id&&process.MainWindowHandle!=IntPtr.Zero&&process.MainModule.FileName==Process.GetCurrentProcess().MainModule.FileName){ShowWindow(process.MainWindowHandle,9);SetForegroundWindow(process.MainWindowHandle);break;}}catch{}
  return false;
 }
 public static int? Command(string[] args){
  if(args.Contains("--driver-status")){using(var service=Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Services\VBAudioVACMME"))return service==null?1:0;}
  if(args.Contains("--remove-user-data")){
   try{string root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MIMO-WPF");RemoveOwnedData(root,root);return 0;}catch{return 2;}
  }
  return null;
 }
 // Validate the entire tree before deleting anything; never follow junctions or symbolic links.
 public static void RemoveOwnedData(string path,string allowedRoot){
  string root=Path.GetFullPath(allowedRoot).TrimEnd(Path.DirectorySeparatorChar);string resolved=Path.GetFullPath(path).TrimEnd(Path.DirectorySeparatorChar);
  if(!string.Equals(root,resolved,StringComparison.OrdinalIgnoreCase)||Path.GetPathRoot(root).TrimEnd('\\')==root)throw new IOException("Invalid data directory");
  if(!Directory.Exists(root))return;
  Validate(root,root+Path.DirectorySeparatorChar);DeleteTree(root);
 }
 static void Validate(string path,string prefix){
  if((File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0)throw new IOException("Data directory contains a link; no data was removed");
  foreach(string entry in Directory.EnumerateFileSystemEntries(path)){
   if(!Path.GetFullPath(entry).StartsWith(prefix,StringComparison.OrdinalIgnoreCase))throw new IOException("Path outside the data directory");
   var attr=File.GetAttributes(entry);if((attr&FileAttributes.ReparsePoint)!=0)throw new IOException("Data directory contains a link; no data was removed");
   if((attr&FileAttributes.Directory)!=0)Validate(entry,prefix);
  }
 }
 static void DeleteTree(string path){foreach(string entry in Directory.EnumerateFileSystemEntries(path)){if((File.GetAttributes(entry)&FileAttributes.Directory)!=0)DeleteTree(entry);else File.Delete(entry);}Directory.Delete(path);}
}
}
