' Inicia o servidor sem abrir janela (usado no inicio automatico do Windows)
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
serverDir = fso.GetParentFolderName(WScript.ScriptFullName)
rootDir = fso.GetParentFolderName(serverDir)
pyw = Trim(fso.OpenTextFile(rootDir & "\config\pythonw.txt").ReadLine)
sh.CurrentDirectory = rootDir
sh.Run """" & pyw & """ """ & serverDir & "\server.py""", 0, False
