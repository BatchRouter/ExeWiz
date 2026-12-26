Option Strict On
Imports System.IO
Imports System.Text.RegularExpressions

Public Class Scene
    Private ReadOnly limit As Integer
    Private value As Integer

    Public Sub New(setting As String)
        If Not Regex.IsMatch(setting, "\A[0-9]{1,3}(?:\r?\n)?\z") OrElse Integer.Parse(setting) = 0 Then
            Throw New InvalidDataException("Expected a limit between 1 and 999.")
        End If
        limit = Integer.Parse(setting)
    End Sub

    Public ReadOnly Property Count As Integer
        Get
            Return value
        End Get
    End Property

    Public Sub Add()
        If value < limit Then value += 1
    End Sub

    Public Sub Undo()
        If value > 0 Then value -= 1
    End Sub

    Public Sub Reset()
        value = 0
    End Sub

    Public Shared Function Wave(t As Double, period As Integer) As Single
        Dim phase = (t Mod period) / period
        Return CSng(2 * Math.Min(phase, 1 - phase))
    End Function

    Public Shared Function Turn(t As Double) As Single
        Return CSng((t Mod 6) * Math.PI / 3)
    End Function

    Public Shared Function Roundness(t As Double) As Single
        Dim m = Wave(t, 6)
        Return m * m * (3 - 2 * m)
    End Function
End Class
