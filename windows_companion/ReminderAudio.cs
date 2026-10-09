using System.Buffers.Binary;
using System.Reflection;

namespace Cue.Companion;

internal static class ReminderAudio
{
    public static byte[]? Embedded(string name)
    {
        var assembly = Assembly.GetExecutingAssembly();
        string? resource = assembly.GetManifestResourceNames().FirstOrDefault(item => item.EndsWith(name, StringComparison.OrdinalIgnoreCase));
        if (resource is null) return null;
        using Stream? stream = assembly.GetManifestResourceStream(resource);
        if (stream is null) return null;
        using var buffer = new MemoryStream();
        stream.CopyTo(buffer);
        return buffer.ToArray();
    }

    // Bundled and uploaded sounds are canonical PCM WAV. Build one finite clip
    // so a short source tone still plays for the selected reminder length.
    public static byte[]? Fit(byte[] source, int seconds)
    {
        if (seconds is < 1 or > 10 || source.Length < 46 ||
            !source.AsSpan(0, 4).SequenceEqual("RIFF"u8) ||
            !source.AsSpan(8, 4).SequenceEqual("WAVE"u8) ||
            !source.AsSpan(12, 4).SequenceEqual("fmt "u8) ||
            !source.AsSpan(36, 4).SequenceEqual("data"u8) ||
            BinaryPrimitives.ReadUInt16LittleEndian(source.AsSpan(20, 2)) != 1)
            return null;

        int rate = BinaryPrimitives.ReadInt32LittleEndian(source.AsSpan(24, 4));
        int align = BinaryPrimitives.ReadUInt16LittleEndian(source.AsSpan(32, 2));
        int declared = BinaryPrimitives.ReadInt32LittleEndian(source.AsSpan(40, 4));
        if (rate <= 0 || align <= 0 || declared <= 0) return null;
        int sourceLength = Math.Min(declared, source.Length - 44);
        sourceLength -= sourceLength % align;
        long wanted = (long)seconds * rate * align;
        if (sourceLength == 0 || wanted > 2 * 1024 * 1024) return null;

        int length = (int)wanted;
        byte[] fitted = new byte[44 + length];
        Buffer.BlockCopy(source, 0, fitted, 0, 44);
        for (int offset = 0; offset < length; offset += sourceLength)
            Buffer.BlockCopy(source, 44, fitted, 44 + offset, Math.Min(sourceLength, length - offset));
        BinaryPrimitives.WriteInt32LittleEndian(fitted.AsSpan(4, 4), 36 + length);
        BinaryPrimitives.WriteInt32LittleEndian(fitted.AsSpan(40, 4), length);
        return fitted;
    }
}
