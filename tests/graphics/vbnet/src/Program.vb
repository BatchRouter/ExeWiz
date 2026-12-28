Option Strict On
Imports System.IO
Imports Raylib_cs
Imports Raylib_cs.Raylib

Module Program
    Function Main(args As String()) As Integer
        Try
            Dim assets = Path.Combine(AppContext.BaseDirectory, "assets")
            Dim tally As New Scene(File.ReadAllText(Path.Combine(assets, "limit.txt")))
            If args.SequenceEqual({"--self-test"}) Then
                Checks.Run()
                Return 0
            End If
            SetConfigFlags(ConfigFlags.ResizableWindow)
            InitWindow(1120, 760, "Orbit Lab")
            Try
                SetWindowMinSize(920, 680)
                SetTargetFPS(60)
                Dim view As New OrbitWindow(assets, tally)
                view.Run()
            Finally
                CloseWindow()
            End Try
            Return 0
        Catch ex As Exception
            Console.Error.WriteLine(ex.Message)
            Return 2
        End Try
    End Function
End Module
