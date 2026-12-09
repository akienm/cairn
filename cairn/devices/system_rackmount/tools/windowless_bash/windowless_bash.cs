// windowless_bash: a GUI-subsystem bash.exe that runs the real Git Bash with no console window.
// Ticket 016e15f25c8b. Built by windowless_bash.py with the in-box csc.exe -target:winexe.
// The caller's command line tail, cwd, environment and std handles pass through unchanged; the
// child runs CREATE_NO_WINDOW inside a kill-on-close Job Object, so killing this process kills
// the whole tree; the child's exit code is returned; one JSON line per command is logged.
using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

static class WindowlessBash
{
    const uint CREATE_SUSPENDED = 0x00000004;
    const uint CREATE_NO_WINDOW = 0x08000000;
    const int STARTF_USESTDHANDLES = 0x00000100;
    const uint HANDLE_FLAG_INHERIT = 0x1;
    const uint JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000;
    const int JobObjectExtendedLimitInformation = 9;
    const uint INFINITE = 0xFFFFFFFF;

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct STARTUPINFO
    {
        public int cb; public string lpReserved, lpDesktop, lpTitle;
        public int dwX, dwY, dwXSize, dwYSize, dwXCountChars, dwYCountChars, dwFillAttribute, dwFlags;
        public short wShowWindow, cbReserved2; public IntPtr lpReserved2, hStdInput, hStdOutput, hStdError;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct PROCESS_INFORMATION { public IntPtr hProcess, hThread; public int dwProcessId, dwThreadId; }

    [StructLayout(LayoutKind.Sequential)]
    struct BASIC_LIMIT
    {
        public long PerProcessUserTimeLimit, PerJobUserTimeLimit; public uint LimitFlags;
        public UIntPtr MinimumWorkingSetSize, MaximumWorkingSetSize; public uint ActiveProcessLimit;
        public UIntPtr Affinity; public uint PriorityClass, SchedulingClass;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct IO_COUNTERS { public ulong a, b, c, d, e, f; }

    [StructLayout(LayoutKind.Sequential)]
    struct EXTENDED_LIMIT
    {
        public BASIC_LIMIT Basic; public IO_COUNTERS Io;
        public UIntPtr ProcessMemoryLimit, JobMemoryLimit, PeakProcessMemoryUsed, PeakJobMemoryUsed;
    }

    [DllImport("kernel32.dll")] static extern IntPtr GetStdHandle(int n);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern IntPtr GetCommandLineW();
    [DllImport("kernel32.dll")] static extern bool SetHandleInformation(IntPtr h, uint mask, uint flags);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern bool CreateProcessW(string app, StringBuilder cmd, IntPtr pa, IntPtr ta, bool inherit,
                                      uint flags, IntPtr env, string cwd, ref STARTUPINFO si, out PROCESS_INFORMATION pi);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern IntPtr CreateJobObjectW(IntPtr a, string name);
    [DllImport("kernel32.dll")] static extern bool SetInformationJobObject(IntPtr job, int cls, ref EXTENDED_LIMIT info, int size);
    [DllImport("kernel32.dll")] static extern bool AssignProcessToJobObject(IntPtr job, IntPtr proc);
    [DllImport("kernel32.dll")] static extern uint ResumeThread(IntPtr h);
    [DllImport("kernel32.dll")] static extern uint WaitForSingleObject(IntPtr h, uint ms);
    [DllImport("kernel32.dll")] static extern bool GetExitCodeProcess(IntPtr h, out uint code);
    [DllImport("kernel32.dll")] static extern bool WriteFile(IntPtr h, byte[] buf, int n, out int written, IntPtr ov);

    // The command line after argv0, exactly as the caller wrote it: never re-quoted.
    static string Tail(string line)
    {
        int i = 0;
        if (line.Length > 0 && line[0] == '"')
        {
            i = line.IndexOf('"', 1);
            i = i < 0 ? line.Length : i + 1;
        }
        else
        {
            while (i < line.Length && line[i] != ' ' && line[i] != '\t') i++;
        }
        while (i < line.Length && (line[i] == ' ' || line[i] == '\t')) i++;
        return line.Substring(i);
    }

    static string Json(string s)
    {
        var b = new StringBuilder("\"");
        foreach (char c in s)
        {
            if (c == '"' || c == '\\') { b.Append('\\').Append(c); }
            else if (c < 0x20) { b.Append("\\u").Append(((int)c).ToString("x4")); }
            else b.Append(c);
        }
        return b.Append('"').ToString();
    }

    static string LogPath()
    {
        string over = Environment.GetEnvironmentVariable("CAIRN_WINDOWLESS_BASH_LOG");
        if (!string.IsNullOrEmpty(over)) return over;
        string home = Environment.GetEnvironmentVariable("USERPROFILE") ?? "";
        return Path.Combine(home, @".cairn\devices\system_rackmount\0\tools\windowless_bash\0\commands.log");
    }

    static void Log(string args, long exit, long ms)
    {
        try
        {
            string p = LogPath();
            Directory.CreateDirectory(Path.GetDirectoryName(p));
            string line = "{\"t\": " + Json(DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ"))
                        + ", \"args\": " + Json(args) + ", \"exit\": " + exit + ", \"ms\": " + ms + "}\n";
            File.AppendAllText(p, line, new UTF8Encoding(false));
        }
        catch (Exception) { }  // the log never breaks the shell
    }

    static int Main()
    {
        string real = Environment.GetEnvironmentVariable("CAIRN_WINDOWLESS_BASH_REAL");
        if (string.IsNullOrEmpty(real)) real = @"C:\Program Files\Git\bin\bash.exe";
        string tail = Tail(Marshal.PtrToStringUni(GetCommandLineW()));
        var cmd = new StringBuilder("\"" + real + "\"" + (tail.Length > 0 ? " " + tail : ""));

        var si = new STARTUPINFO();
        si.cb = Marshal.SizeOf(si);
        si.dwFlags = STARTF_USESTDHANDLES;
        si.hStdInput = GetStdHandle(-10); si.hStdOutput = GetStdHandle(-11); si.hStdError = GetStdHandle(-12);
        foreach (IntPtr h in new[] { si.hStdInput, si.hStdOutput, si.hStdError })
            if (h != IntPtr.Zero && h != new IntPtr(-1)) SetHandleInformation(h, HANDLE_FLAG_INHERIT, HANDLE_FLAG_INHERIT);

        IntPtr job = CreateJobObjectW(IntPtr.Zero, null);
        var lim = new EXTENDED_LIMIT();
        lim.Basic.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
        SetInformationJobObject(job, JobObjectExtendedLimitInformation, ref lim, Marshal.SizeOf(lim));

        var clock = Stopwatch.StartNew();
        PROCESS_INFORMATION pi;
        if (!CreateProcessW(null, cmd, IntPtr.Zero, IntPtr.Zero, true, CREATE_NO_WINDOW | CREATE_SUSPENDED,
                            IntPtr.Zero, null, ref si, out pi))
        {
            int err = Marshal.GetLastWin32Error();
            byte[] msg = Encoding.UTF8.GetBytes("windowless_bash: cannot start " + real + ": win32 error " + err + "\n");
            int n; WriteFile(si.hStdError, msg, msg.Length, out n, IntPtr.Zero);
            Log(tail, 126, clock.ElapsedMilliseconds);
            return 126;
        }
        AssignProcessToJobObject(job, pi.hProcess);
        ResumeThread(pi.hThread);
        WaitForSingleObject(pi.hProcess, INFINITE);
        uint code; GetExitCodeProcess(pi.hProcess, out code);
        Log(tail, code, clock.ElapsedMilliseconds);
        return unchecked((int)code);
    }
}
