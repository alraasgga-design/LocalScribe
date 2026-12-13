using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
using System.Reflection;
[assembly: AssemblyTitle("LocalScribe Interview")]
[assembly: AssemblyVersion("0.1.0.0")]
class Launch {
    [STAThread] static void Main() {
        try {
            string root=AppDomain.CurrentDomain.BaseDirectory;
            string py=Path.Combine(root,"runtime","pythonw.exe");
            string gui=Path.Combine(root,"app","portable.py");
            if(!File.Exists(py)||!File.Exists(gui)) throw new IOException("ZIP 파일 전체를 압축 해제한 폴더에서 실행해 주세요.");
            var p=new ProcessStartInfo(py,"-E -s -B -X utf8 \""+gui+"\"");
            p.WorkingDirectory=root;
            p.UseShellExecute=false;
            p.CreateNoWindow=true;
            p.EnvironmentVariables["TCL_LIBRARY"]=Path.Combine(root,"runtime","tcl","tcl8.6");
            p.EnvironmentVariables["TK_LIBRARY"]=Path.Combine(root,"runtime","tcl","tk8.6");
            p.EnvironmentVariables["HF_HUB_OFFLINE"]="1";
            p.EnvironmentVariables["HF_HUB_DISABLE_TELEMETRY"]="1";
            using(var proc=Process.Start(p)){
                proc.WaitForExit();
                if(proc.ExitCode!=0)throw new Exception("실행 오류가 발생했습니다. 압축 해제 상태와 Visual C++ x64 런타임을 확인해 주세요. ("+proc.ExitCode+")");
            }
        } catch(Exception e) { MessageBox.Show(e.Message,"LocalScribe",MessageBoxButtons.OK,MessageBoxIcon.Error); }
    }
}
