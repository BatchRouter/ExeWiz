Option Strict On
Imports System.IO

Module Checks
    Public Function Counter() As Boolean
        Dim test As New Scene("7" & vbCrLf)
        test.Undo()
        If test.Count <> 0 Then Return False
        For i As Integer = 1 To 10
            test.Add()
        Next
        If test.Count <> 7 Then Return False
        test.Undo()
        If test.Count <> 6 Then Return False
        test.Reset()
        Return test.Count = 0
    End Function

    Public Function Motion() As Boolean
        Return Scene.Roundness(3) = 1 AndAlso Scene.Turn(86400) = 0 AndAlso
            Scene.Wave(1.5, 3) = 1 AndAlso Scene.Wave(3, 4) = 0.5 AndAlso Scene.Roundness(6) = 0
    End Function

    Public Sub Run()
        If Not Counter() OrElse Not Motion() Then Throw New Exception("Motion or tally mismatch")
        For Each raw In {"", "0", "1000", "7x", "-1", "7" & vbLf & vbLf}
            Try
                Dim invalid As New Scene(raw)
                Throw New Exception("Invalid limit accepted")
            Catch ex As InvalidDataException
            End Try
        Next
        Try
            File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "assets", "missing.txt"))
            Throw New Exception("Missing setting accepted")
        Catch ex As FileNotFoundException
        End Try
        Console.WriteLine("Passed counter, motion and settings checks.")
    End Sub
End Module
