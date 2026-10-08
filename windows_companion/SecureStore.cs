using System.Security.Cryptography;
using System.Text.Json;

namespace Cue.Companion;

internal static class SecureStore
{
    private static readonly string DirectoryPath = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Cue", "Companion");
    private static readonly string FilePath = Path.Combine(DirectoryPath, "state.dat");
    private static readonly byte[] Entropy = "Cue Windows companion v1"u8.ToArray();

    public static CompanionState Load()
    {
        try
        {
            if (!File.Exists(FilePath)) return new();
            byte[] plaintext = ProtectedData.Unprotect(File.ReadAllBytes(FilePath), Entropy, DataProtectionScope.CurrentUser);
            return JsonSerializer.Deserialize<CompanionState>(plaintext) ?? new();
        }
        catch (Exception exception) when (exception is IOException or CryptographicException or JsonException)
        {
            throw new InvalidOperationException("Cue could not read this Windows account's saved companion state. It was not erased.", exception);
        }
    }

    public static void Save(CompanionState state)
    {
        Directory.CreateDirectory(DirectoryPath);
        byte[] plaintext = JsonSerializer.SerializeToUtf8Bytes(state);
        byte[] ciphertext = ProtectedData.Protect(plaintext, Entropy, DataProtectionScope.CurrentUser);
        string temporary = FilePath + ".new";
        File.WriteAllBytes(temporary, ciphertext);
        File.Move(temporary, FilePath, true);
    }
}
