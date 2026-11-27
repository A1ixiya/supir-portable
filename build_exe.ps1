# 构建启动器 exe（用系统自带的 C# 编译器，不需要装 VS）

```powershell
$csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $csc /nologo /target:winexe /optimize+ /out:..\图片超分.exe `
      /r:System.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll `
      ..\app\launcher.cs
```

产物 `图片超分.exe` 只有 5 KB，运行时做的事就一件：
用 `runtime\python311\pythonw.exe` 启动 `app\gui.py`（`pythonw` 不带控制台，所以不弹黑框）。
所有路径都基于 `AppDomain.CurrentDomain.BaseDirectory`，整个文件夹随便移动/改名。
