' Inicia o servidor sem abrir janela (usado no inicio automatico do Windows)
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
serverDir = fso.GetParentFolderName(WScript.ScriptFullName)
rootDir = fso.GetParentFolderName(serverDir)
' pythonw.txt e gravado em UTF-8 (caminhos com acento funcionam)
Set st = CreateObject("ADODB.Stream")
st.Type = 2 : st.Charset = "utf-8" : st.Open
st.LoadFromFile rootDir & "\config\pythonw.txt"
pyw = st.ReadText : st.Close
pyw = Trim(Replace(Replace(pyw, vbCr, ""), vbLf, ""))
If Left(pyw, 1) = ChrW(65279) Then pyw = Mid(pyw, 2)
sh.CurrentDirectory = rootDir
sh.Run """" & pyw & """ """ & serverDir & "\server.py""", 0, False
