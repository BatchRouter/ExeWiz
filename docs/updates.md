# Sign, update and recover ExeWiz packages

Updates are off by default. A publisher can sign a package and give it a stable address for future versions. A user can apply an update once or allow a check each time they open the portable file or the installed copy. ExeWiz 0.4.0 supports both .ewz and .ewiz.

Check the minimum launcher in the build report before updating a release feed. Format 3, including [shared payloads](storage.md), requires 0.4. The [ZipWiz option](compression.md) can also produce format 2, which requires 0.3. Update transfers are limited to 4 GiB minus 128 MiB even for format 3. Use a fresh local installation for larger releases.

For a first package, see the [quick start](../README.md), [packaging guide](packaging.md) and [terminal commands](../TERMINAL.md). For native launcher builds and signing, see [platform packaging](../packaging/README.md).

The update address is readable by anyone who receives the package. This includes query parameters and full local paths. Never put access tokens, signed download credentials or personal folders in a distributed update address. Use a public HTTPS address for releases and reserve local paths for private rehearsals.

## Use a signed package

1. Open a file through **Open package** in the desktop app. Expand **Details** to see its app ID, signing public key, signing key fingerprint and package SHA-256. In a terminal, run **ewiz inspect MyApp.ewz**. The JSON field **signer** is the public key in hexadecimal. The **digest** field is the SHA-256 of the entire package file. The fingerprint shown in the desktop app is the SHA-256 of the public key bytes.
2. Compare the public key or its fingerprint with a value from a source you already trust. Compare the package digest if the publisher has shared one for that exact release. A valid signature ties the manifest and payload to a key. ExeWiz has no directory linking keys to publisher identities. An unsigned package shows a null value for **signer**. Native code uses your account's permissions. Browser packages can use your browser's network access.
3. For an update-capable package, use **Check and update** to verify and apply an eligible release once. Use **Update automatically when opening** and **Save preferences** if you want to check on subsequent launches. Manage an installed copy under **Library → Manage**. For a portable file, open that exact file through **Open package** to review its settings again.
4. Keep **Remember permission for this package** unchecked if you prefer to review each portable launch. Installing in the library grants direct launch to the managed copy. Clear **Run directly from my library and shortcut** and save to review an installed package before it runs.

### Control updates from the terminal

Run the following examples from the folder containing the terminal executable. Use the actual path and ID for your app. PowerShell can use **./ewiz** or **.\ewiz.exe** on Windows.

~~~sh
./ewiz inspect MyApp.ewz
./ewiz test MyApp.ewz --json
./ewiz update MyApp.ewz
./ewiz updates MyApp.ewz on
./ewiz updates MyApp.ewz off
./ewiz forget MyApp.ewz
~~~

| Command | Effect |
|---|---|
| **inspect** and **test** | Verify a file and report on its contents. **test** also checks that all targets extract and verify. Neither command runs or installs its contents, checks for updates or saves consent. |
| **update** | Applies an eligible signed replacement once and preserves the existing launch and update preferences. Use **inspect** afterward to check its version. |
| **updates … on** and **updates … off** | Change the preference for future launches. These commands do not check the update source or change direct-launch approval. |
| **forget** | Turns off automatic checks and clears direct-launch approval for that copy. The package stays in place. |
| **run --updates** | Enables the preference as part of opening the app. A launch without this flag still honors an existing opt-in. |
| **install --updates** | Enables the preference for the newly installed copy. |
| **list** | Shows each installed copy's ID, version, path, **approved**, and **updates**. Pass an installed app ID such as **org.example.myapp** to **update**, **updates** or **forget** to control that copy. |

Installing creates a separate copy. Updating the file in Downloads does not update the copy in the library. Likewise, updating a library entry does not replace the original download. Preferences belong to one file's resolved path and digest. Renaming, moving or replacing the file outside ExeWiz can require approval again. ExeWiz carries your choices forward when it completes a verified update itself.

The terminal builder's **R** action from a test report opens the exact tested version after confirmation. It leaves update and launch preferences as they were and skips the update check for that launch. See the [terminal guide](../TERMINAL.md).

## Run a local update rehearsal

Create a tiny HTML fixture, sign versions 1.0.0 and 1.1.0 with a fresh test key, then update the portable file and installed copy independently. Every package and receipt stays in a new temporary directory. The source is a local file, so these steps use no network and never run the app. **--yes** approves installation of this known fixture in the isolated profile. No desktop handler is registered. A notice about an unavailable menu shortcut is expected.

Run the section for your system from the extracted kit directory. The temporary directory stays available for inspection at the printed path. After reading the results, you can delete that exact rehearsal directory. It contains the rehearsal key, which should stay separate from a real publisher key.

### Windows PowerShell

~~~powershell
& {
    $ewiz = (Resolve-Path -LiteralPath '.\ewiz.exe' -ErrorAction Stop).Path
    $lab = Join-Path ([System.IO.Path]::GetTempPath()) ('exewiz-updates-' + [guid]::NewGuid())
    $source = Join-Path $lab 'site'
    $entry = Join-Path $source 'index.html'
    $portable = Join-Path $lab 'Portable.ewz'
    $latest = Join-Path $lab 'latest.ewz'
    $appId = 'org.example.update-demo'
    $oldProfile = [Environment]::GetEnvironmentVariable('EXEWIZ_HOME', 'Process')

    function Invoke-Ewiz {
        & $ewiz @args
        if ($LASTEXITCODE -ne 0) { throw "ewiz failed with exit code $LASTEXITCODE" }
    }

    try {
        New-Item -ItemType Directory -Path $source -Force -ErrorAction Stop | Out-Null
        $env:EXEWIZ_HOME = Join-Path $lab 'profile'
        Set-Content -LiteralPath $entry -Encoding utf8 -Value '<!doctype html><title>Fixture 1.0.0</title>'
        Invoke-Ewiz quick $source --name 'Update Demo' --id $appId --version 1.0.0 --update $latest -o $portable
        Invoke-Ewiz test $portable
        Invoke-Ewiz install $portable --yes

        Set-Content -LiteralPath $entry -Encoding utf8 -Value '<!doctype html><title>Fixture 1.1.0</title>'
        Invoke-Ewiz quick $source --name 'Update Demo' --id $appId --version 1.1.0 --update $latest -o $latest
        Invoke-Ewiz test $latest

        Invoke-Ewiz updates $portable on
        Invoke-Ewiz update $portable
        Invoke-Ewiz inspect $portable
        Invoke-Ewiz list

        Invoke-Ewiz update $appId
        Invoke-Ewiz list
        Invoke-Ewiz forget $portable
        Write-Output "Rehearsal files are in $lab"
    } finally {
        [Environment]::SetEnvironmentVariable('EXEWIZ_HOME', $oldProfile, 'Process')
    }
}
~~~

### macOS and Linux shell

~~~sh
(
    set -eu
    ewiz="$PWD/ewiz"
    test -x "$ewiz"
    temp_dir="$(printenv TMPDIR || printf '%s' /tmp)"
    lab="$(mktemp -d "$temp_dir/exewiz-updates.XXXXXXXX")"
    lab="$(cd "$lab" && pwd -P)"
    source="$lab/site"
    portable="$lab/Portable.ewz"
    latest="$lab/latest.ewz"
    app_id="org.example.update-demo"
    export EXEWIZ_HOME="$lab/profile"
    mkdir "$source"
    printf '%s\n' '<!doctype html><title>Fixture 1.0.0</title>' > "$source/index.html"
    "$ewiz" quick "$source" --name 'Update Demo' --id "$app_id" --version 1.0.0 --update "$latest" -o "$portable"
    "$ewiz" test "$portable"
    "$ewiz" install "$portable" --yes

    printf '%s\n' '<!doctype html><title>Fixture 1.1.0</title>' > "$source/index.html"
    "$ewiz" quick "$source" --name 'Update Demo' --id "$app_id" --version 1.1.0 --update "$latest" -o "$latest"
    "$ewiz" test "$latest"

    "$ewiz" updates "$portable" on
    "$ewiz" update "$portable"
    "$ewiz" inspect "$portable"
    "$ewiz" list

    "$ewiz" update "$app_id"
    "$ewiz" list
    "$ewiz" forget "$portable"
    printf 'Rehearsal files are in %s\n' "$lab"
)
~~~

The first **inspect** after the portable update should show version **1.1.0**. At that point **list** should show version **1.0.0** with automatic updates off. The second **list** should show **1.1.0** with automatic updates still off. The explicit update applied the same signature rules as an automatic check without enabling future checks. The final **forget** removes the portable copy's update and launch approvals. PowerShell restores your original **EXEWIZ_HOME** on exit. The shell sample sets it in a subshell.

## Publish and maintain a signed release

1. **Fix the release identity.** Choose an ID, display name, launch mode and exact stable HTTPS address before the first release. Use the address that will keep serving your current package. Every candidate must preserve its original ID, name, mode, signing public key, update-source string and existing target coverage. An identical package digest means the file is up to date. A different package must increase the semantic version, such as **1.0.0** to **1.1.0**. A build-metadata change like **1.0.0+build2** has the same semantic precedence as **1.0.0**.
2. **Build in a private publisher profile.** A nonempty **--update** address or the **update** field in a recipe causes automatic signing. Use **--sign** to sign a package without an update address. The graphical packager offers the same option under **Package ID and updates**. Build with the same profile or restore the same private key for every release.
3. **Test and archive the complete package.** Verify with **ewiz test Release.ewz --json** and check that it exits successfully and sets **ok** to **true**. Archive the versioned package, test results, SHA-256 and public key. Run trusted builds on the actual operating systems you support. A good package can still have incompatible libraries, missing dependencies or rejected native signatures.
4. **Publish the versioned file and advance the stable address.** Make the stable address serve the bytes of the tested package with HTTP status 200. HTTPS redirects are supported with a finite limit. Use a URL with no embedded credentials or fragment. The client fetches the complete archive. A release notes page, JSON response or authenticated download workflow cannot serve as the update file. Upload and check the new version before replacing the stable copy. Keep old versioned files available for manual recovery and configure any caching so the stable address can deliver current bytes.
5. **Publish key and release checksums independently.** Share the full public key from **ewiz inspect** or the key fingerprint from the desktop review through a known publisher channel. Share the package SHA-256 separately for each version. Provide a download and release notes people can find without enabling automatic updates. Verify downloads by a separate client before announcing the release.

Run this example from the root of the ExeWiz source checkout containing **examples/Orbit**. Use **ewiz** on your PATH or substitute the full path to your kit executable. Replace the placeholder URL with a stable location you control before building for users. These commands create files in the current folder and do not publish them.

~~~sh
ewiz quick examples/Orbit --name 'My Orbit' --id org.example.myorbit --version 1.0.0 --update https://downloads.example.com/orbit/latest.ewz -o MyOrbit-1.0.0.ewz
ewiz test MyOrbit-1.0.0.ewz --json
ewiz inspect MyOrbit-1.0.0.ewz
~~~

For the next release, edit the app files, change **--version** to **1.1.0** and write **MyOrbit-1.1.0.ewz**. Use explicit **--name** and **--id** values so a renamed folder or packaging setup keeps the same identity. For a native build, set **update** in the JSON recipe and use **ewiz pack**. See the [architecture and format limits](../ARCHITECTURE.md).

### Keep the publisher key private

ExeWiz creates **publisher.ewiz-key** on first use of signing. It is a 32-byte Ed25519 seed file. There is one local publishing key per profile. Typical default locations are **%LOCALAPPDATA%\ExeWiz** on Windows, **~/.local/share/ExeWiz** on Linux and **~/Library/Application Support/ExeWiz** on macOS. An absolute **EXEWIZ_HOME** selects a different profile.

- Keep your production key in a private publishing profile outside every package source tree. Use an account with restricted access. Keep the file out of Git, logs, release artifacts, shared folders and any uploaded support samples. The preview stores a private file on disk and does not provide a hardware keystore.
- Back up the key through protected storage before your first signed release. If you move to a new publishing machine, restore that exact file privately before building. Keep it owner-only on Unix systems, where ExeWiz checks its permission bits. Before publishing, verify that the produced package has the original public key.
- Use distinct temporary profiles for update rehearsals and separate keys for any project you want to distribute independently. The package contains the public key and signature used for verification.
- If the key is lost, restore a trusted backup. If it is compromised, stop distributing packages with that key and tell users through a channel they already trust. Ask them to turn off updates or forget the old approvals, then verify the replacement release and key independently. The preview has no key rotation or revocation mechanism. An existing installation tied to the old key needs manual replacement. A warning on the update site alone cannot revoke local approval.

Package signing and native OS code signing serve separate roles. Keep the platform signing and notarization steps for the binaries and launcher where appropriate. See [platform packaging](../packaging/README.md).

## What happens during an update

1. ExeWiz reads the source in the current package and stages the candidate alongside the selected copy. A network source uses HTTPS with HTTPS-only redirects. A local source needs an absolute file path ending in .ewz or .ewiz. Allow space for both the current package and the candidate during replacement.
2. ExeWiz reads and verifies the complete candidate. The signed manifest covers app metadata and the hashes of all files. An update checks the original public key and release identity before looking for a higher version. It checks the original file and preferences again before replacement.
3. ExeWiz prepares a receipt bound to the exact new digest and replaces the package from the temporary file. An interrupted replacement can require a new review. Inspect the remaining file before trying again.
4. On launch, ExeWiz verifies the selected payload and prepares its working files. The app opens when the launch was approved. Its documents and settings use the app's own storage and migration rules.

## Diagnose and recover

| What you see | What to check or do |
|---|---|
| The app is up to date | The downloaded or local candidate has the same archive digest. If you expected a release, verify the bytes at the stable URL and check CDN caches or the local test path. |
| No signed update source | The package must have both an update address and a valid signature. Obtain an update-enabled release from the publisher and verify the identity before switching. |
| Publisher signing key differs | Stop and compare the key with a trusted publisher channel. For your own build, inspect the publishing profile and confirm you restored the original private key. A legitimate key change still requires manual replacement. |
| Different identity, changed source or mode, or dropped targets | Compare the package metadata and the publisher recipe. Correct unintentional changes before rebuilding. Distribute an intentionally different package as a new, independently approved release. |
| Older or changed same-version build | Leave the currently approved release in place. A publisher must ship a higher semantic version for automatic adoption. Use a deliberate manual recovery when you need an older release. |
| Verification failed, timed out, or update is unavailable | Check that the source serves a complete package, then use **ewiz test** on a separately saved copy to diagnose the archive. Keep automatic checks off while investigating. A normal launch can use its verified local file when an update fails. |
| Cannot write next to the file or cannot replace it | Move or copy a portable package to a writable folder and reopen it to confirm settings. Close the app and any program holding the file open. Check available disk space and file permissions. Retry with **update** after inspecting the current copy. |
| App asks for approval after an interruption or external replacement | Use **inspect** or **test** and confirm the exact version, digest and publisher again. Approvals belong to a digest. A missing, changed or damaged receipt can return a package to first-use review. |
| A damaged installed copy is reported | Close ExeWiz and move only the specific damaged file reported by the library out of the **apps** directory for inspection. Keep your original package and user data. Verify a fresh package, then reinstall it. Healthy entries stay available. |
| Older native release fails to start after recovery | Check whether it can read the application data written by the newer version. Use the publisher's backup or migration guidance. ExeWiz leaves app data migrations to the publisher. |

### Roll back deliberately

Automatic updates only move forward. To recover after a release problem, close the app and disable updates on the affected copy. Get the exact prior file from a trusted source and use **test** and **inspect** before granting approval. Keep the updated file separately if it may help diagnose the problem.

- For a portable launch, open the archived package from its own path and review it again. Leave updates off for that copy while recovering. You can try it independently before choosing whether to replace your current file.
- For an installed app, back up relevant data, remove the managed entry through **Library → Manage → Remove** or **ewiz remove APP_ID**, then install the verified prior package with updates off. This is also the manual route for an unsigned replacement or an intentional signing-key change. The original source package and app data outside ExeWiz's managed files are separate.
- Keep routine saves in the app's normal user-data directory. If the running app wrote next to its executable, ExeWiz can preserve the previous working tree under its **saved** directory when rebuilding. Review the path it reports for any files you need. The preview does not migrate those files into the next version. Close applications and copy any data you need before manually clearing cached working files.

After an interrupted managed transfer, the next managed copy or removal clears the reserved `apps/.exewiz-managed-copy.part` file under the profile lock. A directory or symbolic link there stops the operation. Portable updates keep their temporary files beside the original package.

There is no background polling, incremental download, automatic rollback or guarantee that a web server is serving the newest release. A launch-time check may transfer one complete candidate even when its digest is unchanged. It gives up after a minute and opens the verified local copy. **Check and update** and `ewiz update` wait up to an hour, so use them for large packages. For large packages or limited connections, leave automatic checks off and choose when to apply an update. See the [update and consent rules](../ARCHITECTURE.md#execution).
