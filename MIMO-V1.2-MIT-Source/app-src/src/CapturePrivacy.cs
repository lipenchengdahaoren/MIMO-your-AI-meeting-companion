using System;using System.Runtime.InteropServices;using System.Windows;using System.Windows.Interop;
namespace Mimo { public static class CapturePrivacy {
 [DllImport("user32.dll",SetLastError=true)] static extern bool SetWindowDisplayAffinity(IntPtr window,uint affinity);
 [DllImport("user32.dll",SetLastError=true)] public static extern bool GetWindowDisplayAffinity(IntPtr window,out uint affinity);
 public static bool Exclude(Window window){var h=new WindowInteropHelper(window).Handle;if(h==IntPtr.Zero)return false;uint value;return SetWindowDisplayAffinity(h,0x11)&&GetWindowDisplayAffinity(h,out value)&&value==0x11;}
}}