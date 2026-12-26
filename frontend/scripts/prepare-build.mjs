import { spawnSync } from 'node:child_process';
import path from 'node:path';

// Windows cloud-file reparse points can confuse Next's directory cleanup.
// Remove only the verified, generated build directory with the native file provider.
if (process.platform === 'win32') {
  const script = `
    $expected = [IO.Path]::GetFullPath((Join-Path $env:DOCUMIND_PROJECT_ROOT '.next-documind'))
    if (-not (Test-Path -LiteralPath $expected)) { exit 0 }
    $root = (Resolve-Path -LiteralPath $expected).Path
    if ($root -ne $expected) { throw 'Unexpected build output path' }
    $ErrorActionPreference = 'Stop'
    $items = @(Get-Item -LiteralPath $root -Force) + @(Get-ChildItem -LiteralPath $root -Recurse -Force)
    foreach ($item in $items) {
      if ($item.FullName -ne $root -and -not $item.FullName.StartsWith($root + [IO.Path]::DirectorySeparatorChar)) { throw 'Unexpected build item path' }
      if ($item.LinkType) { throw 'Build output contains a link; clean it manually before building' }
      if (($item.Attributes -band [IO.FileAttributes]::ReadOnly) -ne 0) {
        $item.Attributes = ($item.Attributes -band (-bnot [int][IO.FileAttributes]::ReadOnly))
      }
    }
    Remove-Item -LiteralPath $root -Recurse -Force
  `;
  const result = spawnSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command', script], {
    stdio: 'inherit', env: { ...process.env, DOCUMIND_PROJECT_ROOT: path.resolve(process.cwd()) }
  });
  if (result.error) throw result.error;
  if (result.status !== 0) process.exit(result.status ?? 1);
}
