(() => {
  const FIRSTBOOT_KEY = "nexus-firstboot-done";

  const FIRSTBOOT_STEPS = [
    {
      id: "welcome",
      title: "Welcome to NEXUS OS",
      summary: "NEXUS OS pairs a dark-first desktop experience with Linux Mint's Ubuntu-based APT ecosystem and Cinnamon desktop."
    },
    {
      id: "theme",
      title: "Choose Your Theme",
      summary: "Pick a built-in NEXUS theme preset (Midnight, Nebula, Arctic, Emerald, or Solar) and Light/Dark preference."
    },
    {
      id: "wallpaper",
      title: "Select a Wallpaper",
      summary: "Choose a verified photographic background or customise later in Settings."
    },
    {
      id: "network",
      title: "Network & Updates",
      summary: "Verify connectivity and keep Linux Mint security updates current via Mint Update Manager or APT."
    },
    {
      id: "apps",
      title: "Optional Applications",
      summary: "Install curated apps like GameMode, Lutris, Heroic, or LibreOffice safely from NEXUS Store."
    },
    {
      id: "gaming",
      title: "Gaming & Hardware Readiness",
      summary: "Inspect Vulkan/Mesa drivers, Steam & Proton compatibility, controllers, and Gaming Mode in Gaming Hub."
    },
    {
      id: "security",
      title: "Privacy, Security & Desktop Tour",
      summary: "Review UFW firewall, UEFI Secure Boot, LUKS encryption, and shortcuts (Alt+F4 close, Ctrl+Alt+Arrow snap/workspace)."
    }
  ];

  const EDITIONS = [
    {
      id: "cinnamon",
      label: "NEXUS Standard (Cinnamon)",
      arch: "amd64",
      minRamMib: 2048,
      recRamMib: 4096,
      firmware: "UEFI x64 & Legacy BIOS",
      iso: "nexus-os-22.3-cinnamon-amd64.iso",
      notes: "Flagship Cinnamon desktop, Mint 22.3 base, full visual & gaming suite."
    },
    {
      id: "xfce",
      label: "NEXUS Desktop (Xfce)",
      arch: "amd64",
      minRamMib: 2048,
      recRamMib: 4096,
      firmware: "UEFI x64 & Legacy BIOS",
      iso: "nexus-os-22.3-xfce-amd64.iso",
      notes: "Balanced Xfce desktop for everyday 64-bit laptops and modest GPUs."
    },
    {
      id: "lite-lxqt",
      label: "NEXUS Lite (LXQt)",
      arch: "amd64",
      minRamMib: 512,
      recRamMib: 1024,
      firmware: "UEFI x64 & Legacy BIOS",
      iso: "nexus-os-22.3-lite-lxqt-amd64.iso",
      notes: "Friendly lightweight LXQt desktop with ZRAM swap; boots in 512 MiB+."
    },
    {
      id: "lite",
      label: "NEXUS Lite (Openbox 64-bit)",
      arch: "amd64",
      minRamMib: 512,
      recRamMib: 1024,
      firmware: "UEFI x64 & Legacy BIOS",
      iso: "nexus-os-22.3-lite-amd64.iso",
      notes: "Ultra-lean Openbox + tint2 shell for 512–1024 MiB 64-bit hardware."
    },
    {
      id: "lite-i386",
      label: "NEXUS Lite 32-bit (Openbox i386)",
      arch: "i386",
      minRamMib: 512,
      recRamMib: 512,
      firmware: "Legacy BIOS & 32-bit IA32 UEFI (BOOTIA32.EFI)",
      iso: "nexus-os-12-lite-i386.iso",
      notes: "Debian 12 32-bit Openbox edition (140 MiB idle RAM) for legacy BIOS & Bay Trail 32-bit UEFI."
    },
    {
      id: "lite-arm64",
      label: "NEXUS Lite ARM64 (Openbox aarch64)",
      arch: "arm64",
      minRamMib: 512,
      recRamMib: 1024,
      firmware: "ARM64 UEFI (BOOTAA64.EFI)",
      iso: "nexus-os-12-lite-arm64.iso",
      notes: "Debian 12 ARM64 Openbox edition for ARM64 UEFI PCs, Raspberry Pi 4/5 (EDK2 UEFI), Pinebook Pro, & Apple Silicon VMs."
    }
  ];

  function recommendEdition(specs = {}) {
    const arch = String(specs.arch || "x86_64").toLowerCase();
    const ram = Number(specs.ramMib) || 2048;
    const fw = String(specs.firmware || "uefi-x64").toLowerCase();
    if (arch === "aarch64" || arch === "arm64" || fw === "uefi-arm64") {
      return {
        edition: EDITIONS.find(e => e.id === "lite-arm64"),
        reason: "ARM64 (aarch64) architecture detected — requires the ARM64 kernel and BOOTAA64.EFI in NEXUS Lite ARM64."
      };
    }
    if (arch === "i386" || arch === "i686" || fw === "uefi-ia32") {
      return {
        edition: EDITIONS.find(e => e.id === "lite-i386"),
        reason: fw === "uefi-ia32"
          ? "32-bit IA32 UEFI firmware requires BOOTIA32.EFI and 32-bit Debian kernel."
          : "32-bit CPU detected — requires the i386 kernel in NEXUS Lite 32-bit."
      };
    }
    if (ram < 1024) {
      return { edition: EDITIONS.find(e => e.id === "lite"), reason: `${ram} MiB 64-bit RAM fits best with Openbox + ZRAM.` };
    }
    if (ram < 2048) {
      return { edition: EDITIONS.find(e => e.id === "lite-lxqt"), reason: `${ram} MiB 64-bit RAM pairs well with LXQt + ZRAM.` };
    }
    if (ram < 3584) {
      return { edition: EDITIONS.find(e => e.id === "xfce"), reason: `${ram} MiB RAM gives crisp Xfce performance with headroom.` };
    }
    return { edition: EDITIONS.find(e => e.id === "cinnamon"), reason: `${ram} MiB 64-bit RAM supports the flagship Cinnamon desktop.` };
  }

  function installerServiceAvailable() {
    try {
      return Boolean(window.NexusNativeServices?.status("installer")?.available);
    } catch {
      return false;
    }
  }

  function readPreflight() {
    if (!installerServiceAvailable()) return { available: false, data: null, error: null };
    try {
      const data = window.NexusNativeServices.call("installer", "preflight");
      return { available: true, data: data && typeof data === "object" ? data : {}, error: null };
    } catch (err) {
      return { available: false, data: null, error: err?.message || "Installer preflight unavailable." };
    }
  }

  function node(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined) el.textContent = String(text);
    return el;
  }

  function readStorage(key) {
    try {
      return window.localStorage.getItem(key);
    } catch {
      return null;
    }
  }

  function writeStorage(key, value) {
    try {
      window.localStorage.setItem(key, value);
    } catch {
      // Ignore storage restrictions in browser preview.
    }
  }

  function render() {
    const live = installerServiceAvailable();
    return `
      <section class="welcome-app" aria-labelledby="welcomeTitle">
        <header class="app-heading">
          <div>
            <p class="app-eyebrow">NEXUS SETUP &amp; INSTALLER</p>
            <h2 class="content-title" id="welcomeTitle">NEXUS Welcome &amp; Installer</h2>
            <p class="content-sub">${live ? "Connected to Linux Mint hardware preflight & Ubiquity launcher." : "Interactive first-boot walkthrough & live-session installer guide (browser preview)."}</p>
          </div>
          <span class="integration-status">${live ? "Live Host Connected" : "Preview Mode"}</span>
        </header>
        <div class="quantum-tabs" role="tablist" aria-label="Welcome and Installer modes">
          <button type="button" class="quantum-tab active" data-welcome-mode="firstboot">First-Boot Setup</button>
          <button type="button" class="quantum-tab" data-welcome-mode="editions">Editions &amp; USB Flash Hub</button>
          <button type="button" class="quantum-tab" data-welcome-mode="installer">Install NEXUS OS (Ubiquity)</button>
        </div>
        <div id="welcomePanel" style="margin-top:14px"></div>
        <p class="integration-note" id="welcomeStatus" role="status"></p>
      </section>`;
  }

  function mount(root, context = {}) {
    const panel = root.querySelector("#welcomePanel");
    const statusEl = root.querySelector("#welcomeStatus");
    const modeTabs = [...root.querySelectorAll("[data-welcome-mode]")];
    let mode = "firstboot";
    let stepIndex = 0;
    let selectedEditionId = "cinnamon";
    const advisorInput = { arch: "x86_64", ramMib: 2048, firmware: "uefi-x64" };
    let usbScanResult = null;
    let isoVerifyResult = null;
    let isoPathValue = "";
    let expectedShaValue = "";
    let selectedUsbDevice = "";

    const setStatus = (msg, isError = false) => {
      if (!statusEl) return;
      statusEl.textContent = msg;
      statusEl.classList.toggle("error", isError);
    };

    const drawFirstBoot = () => {
      const step = FIRSTBOOT_STEPS[stepIndex];
      const done = readStorage(FIRSTBOOT_KEY) === "true";
      const card = node("article", "content-card");
      card.append(
        node("p", "settings-kicker", `STEP ${stepIndex + 1} OF ${FIRSTBOOT_STEPS.length}`),
        node("h3", "", step.title),
        node("p", "", step.summary)
      );

      if (step.id === "theme") {
        const currentTheme = readStorage("nexus-theme-preset") || "midnight";
        const presets = Object.values(window.NexusPersonalisationCatalog?.THEME_PRESETS || {});
        const row = node("div", "theme-preset-grid");
        presets.forEach(p => {
          const selected = p.id === currentTheme;
          const btn = node("button", `theme-preset-btn${selected ? " selected" : ""}`, p.label);
          btn.type = "button";
          btn.dataset.welcomeTheme = p.id;
          btn.setAttribute("aria-pressed", String(selected));
          row.append(btn);
        });
        card.append(row);
      } else if (step.id === "wallpaper") {
        const currentWp = readStorage("nexus-wallpaper") || "alpine-ridge";
        const wps = (window.NexusPersonalisationCatalog?.WALLPAPERS || []).slice(0, 4);
        const row = node("div", "theme-preset-grid");
        wps.forEach(w => {
          const selected = w.id === currentWp;
          const btn = node("button", `theme-preset-btn${selected ? " selected" : ""}`, `${w.label} (${w.photographer})`);
          btn.type = "button";
          btn.dataset.welcomeWallpaper = w.id;
          btn.setAttribute("aria-pressed", String(selected));
          row.append(btn);
        });
        card.append(row);
      } else if (step.id === "apps") {
        card.append(node("p", "settings-hint", "Recommended optional apps: Firefox, LibreOffice, VLC, GameMode, and Lutris (all explicitly installed via APT or Flathub)."));
        const btn = node("button", "action-button secondary-button", "Open NEXUS Store");
        btn.type = "button";
        btn.dataset.welcomeLaunch = "software";
        card.append(btn);
      } else if (step.id === "gaming") {
        const btn = node("button", "action-button secondary-button", "Open Gaming Hub");
        btn.type = "button";
        btn.dataset.welcomeLaunch = "gaming";
        card.append(btn);
      } else if (step.id === "security") {
        card.append(node("p", "settings-hint", "Recovery & diagnostics: run `nexus-recovery --diagnose` in Terminal or consult docs/RECOVERY_AND_BOOT.md."));
        const btn = node("button", "action-button secondary-button", "Open Settings & Security Overview");
        btn.type = "button";
        btn.dataset.welcomeLaunch = "settings";
        card.append(btn);
      }

      const nav = node("div", "");
      nav.style.cssText = "display:flex;gap:8px;flex-wrap:wrap;margin-top:14px";
      const backBtn = node("button", "action-button secondary-button", "Back");
      backBtn.type = "button";
      backBtn.disabled = stepIndex === 0;
      backBtn.dataset.welcomeNav = "prev";

      const nextBtn = node(
        "button",
        "action-button primary",
        stepIndex === FIRSTBOOT_STEPS.length - 1 ? "Finish Setup" : "Next"
      );
      nextBtn.type = "button";
      nextBtn.dataset.welcomeNav = stepIndex === FIRSTBOOT_STEPS.length - 1 ? "finish" : "next";

      const skipBtn = node("button", "action-button secondary-button", done ? "Setup Completed" : "Skip Remaining Steps");
      skipBtn.type = "button";
      skipBtn.dataset.welcomeNav = "skip";

      nav.append(backBtn, nextBtn, skipBtn);
      card.append(nav);
      panel.append(card);
    };

    const drawInstaller = () => {
      const pre = readPreflight();
      if (pre.error) setStatus(pre.error, true);
      const hwCard = node("article", "content-card");
      hwCard.append(
        node("h3", "", "Linux Mint Ubiquity Installer & Hardware Check"),
        node("p", "", "NEXUS OS uses Linux Mint's Ubiquity installer for partitioning, optional LUKS encryption, user account creation, and GRUB bootloader installation. Passwords are entered only inside Ubiquity and never stored in plaintext.")
      );

      const dl = node("dl", "store-detail-metadata");
      const hw = pre.data?.hardware;
      const editionName = pre.data?.edition && pre.data.edition !== "unknown" ? pre.data.edition : "Standard/Xfce";
      const minRam = pre.data?.requirements?.edition_min_ram_mib || 2048;
      const sbState = pre.data?.secure_boot_status?.secure_boot_state || "unavailable";
      const dualBootDetected = pre.data?.dual_boot_detection?.dual_boot_candidates_detected;
      const netReady = pre.data?.network_requirements?.network_currently_ready;
      const diskSummary = hw?.disks?.length
        ? hw.disks.map(d => `${d.device} (${d.size}, ${d.model})`).join(", ")
        : (pre.available ? "None detected" : "Unavailable in browser preview");
      [
        ["Edition", pre.available ? `${editionName} (min ${minRam} MiB RAM)` : "Unavailable in browser preview"],
        ["Architecture / Firmware", pre.available ? `${pre.data.arch} · ${pre.data.firmware} (Secure Boot: ${sbState})` : "Unavailable (requires x86_64 UEFI or BIOS host)"],
        ["CPU", hw?.cpu || "Unavailable"],
        ["Memory", hw?.ram_total_mib ? `${hw.ram_total_mib} MiB (min ${minRam} MiB)` : "Unavailable"],
        ["Target disks / Root free", pre.available ? `${diskSummary}${hw?.root_free_gib != null ? ` · / free: ${hw.root_free_gib} GiB` : ""}` : "Unavailable in browser preview"],
        ["Network (offline install ok)", pre.available ? (netReady ? "Connected (online updates available)" : "Offline (local ISO install supported)") : "Unavailable in browser preview"],
        ["Dual-boot / Existing OS", pre.available ? (dualBootDetected ? "Existing OS partitions detected — use 'Something else' or --keep-efi" : "No conflicting OS partitions detected") : "Unavailable in browser preview"],
        ["Ubiquity installer", pre.available ? (pre.data.ubiquity_available ? "Ready (live session)" : "Not installed on this non-live host") : "Unavailable in browser preview"]
      ].forEach(([k, v]) => dl.append(node("dt", "", k), node("dd", "", v)));
      hwCard.append(dl);

      if (pre.available && Array.isArray(pre.data?.structured_warnings) && pre.data.structured_warnings.length > 0) {
        const warnList = node("ul", "");
        warnList.style.cssText = "margin:8px 0 0 18px;font-size:12px";
        pre.data.structured_warnings.slice(0, 4).forEach(w => {
          warnList.append(node("li", "", `[${String(w.severity || "info").toUpperCase()}] ${w.problem} (${w.recommended_action})`));
        });
        hwCard.append(warnList);
      }

      const optCard = node("article", "content-card");
      optCard.style.marginTop = "12px";
      optCard.append(
        node("h3", "", "Partitioning, Encryption & Recovery Guidance"),
        node("p", "", "Supported Ubiquity modes: (1) Install alongside existing OS, (2) Erase disk and install NEXUS OS, (3) Manual partitioning (Something else), and optional LUKS Full-Disk Encryption. Save any LUKS passphrase securely offline. For boot diagnostics or recovery, run `nexus-recovery --diagnose` or see docs/RECOVERY_AND_BOOT.md.")
      );

      const confirmLabel = node("label", "");
      confirmLabel.style.cssText = "display:flex;gap:8px;align-items:flex-start;margin:10px 0;font-size:12px";
      const confirmBox = document.createElement("input");
      confirmBox.type = "checkbox";
      confirmBox.id = "installerDestructiveConfirm";
      const confirmSpan = node("span", "", "I understand disk partitioning and formatting are irreversible once confirmed inside Ubiquity.");
      confirmLabel.append(confirmBox, confirmSpan);

      const launchBtn = node("button", "action-button primary", "Launch Linux Mint Ubiquity Installer");
      launchBtn.type = "button";
      launchBtn.dataset.welcomeAction = "launch-ubiquity";
      launchBtn.disabled = !pre.available || !pre.data?.ubiquity_available;
      optCard.append(confirmLabel, launchBtn);

      panel.append(hwCard, optCard);
    };

    const drawEditionsHub = () => {
      const pre = readPreflight();
      const hw = pre.data?.hardware;
      const liveSpec = pre.available
        ? {
            arch: String(pre.data?.arch || "x86_64").toLowerCase(),
            ramMib: Number(hw?.ram_total_mib) || 2048,
            firmware: (String(pre.data?.arch || "").toLowerCase().includes("aarch64") || String(pre.data?.arch || "").toLowerCase().includes("arm64"))
              ? "uefi-arm64"
              : (String(pre.data?.firmware || "").toLowerCase().includes("bios") ? "bios" : "uefi-x64")
          }
        : advisorInput;
      const rec = recommendEdition(liveSpec);

      const advisorCard = node("article", "content-card");
      advisorCard.append(
        node("h3", "", "6-Edition Hardware Recommender"),
        node(
          "p",
          "settings-hint",
          pre.available
            ? "Auto-recommended from your live machine architecture, RAM, and firmware."
            : "Browser preview — pick your target PC's CPU, RAM, and firmware to match the right NEXUS OS ISO."
        )
      );

      if (!pre.available) {
        const simRow = node("div", "");
        simRow.style.cssText = "display:flex;gap:8px;flex-wrap:wrap;margin:8px 0";
        const archSel = document.createElement("select");
        archSel.id = "welcomeAdvArch";
        if (typeof archSel.setAttribute === "function") archSel.setAttribute("aria-label", "Target CPU architecture");
        [["x86_64", "64-bit x86 (x86_64)"], ["i386", "32-bit x86 (i386 / i686)"], ["aarch64", "64-bit ARM (aarch64 / arm64)"]].forEach(([v, lbl]) => {
          const o = document.createElement("option");
          o.value = v;
          o.textContent = lbl;
          if (v === advisorInput.arch) o.selected = true;
          archSel.append(o);
        });
        const ramSel = document.createElement("select");
        ramSel.id = "welcomeAdvRam";
        if (typeof ramSel.setAttribute === "function") ramSel.setAttribute("aria-label", "Target RAM");
        [[512, "512 MiB RAM"], [1024, "1 GiB RAM"], [2048, "2 GiB RAM"], [4096, "4+ GiB RAM"]].forEach(([v, lbl]) => {
          const o = document.createElement("option");
          o.value = String(v);
          o.textContent = lbl;
          if (v === advisorInput.ramMib) o.selected = true;
          ramSel.append(o);
        });
        const fwSel = document.createElement("select");
        fwSel.id = "welcomeAdvFw";
        if (typeof fwSel.setAttribute === "function") fwSel.setAttribute("aria-label", "Target firmware");
        [["uefi-x64", "UEFI x64 (64-bit)"], ["uefi-ia32", "UEFI IA32 (32-bit)"], ["uefi-arm64", "UEFI ARM64 (BOOTAA64.EFI)"], ["bios", "Legacy BIOS"]].forEach(([v, lbl]) => {
          const o = document.createElement("option");
          o.value = v;
          o.textContent = lbl;
          if (v === advisorInput.firmware) o.selected = true;
          fwSel.append(o);
        });
        const matchBtn = node("button", "action-button secondary-button", "Match Edition");
        matchBtn.type = "button";
        matchBtn.dataset.welcomeAction = "match-edition";
        simRow.append(archSel, ramSel, fwSel, matchBtn);
        advisorCard.append(simRow);
      }

      const recBanner = node("aside", "store-trust-note");
      recBanner.append(
        node("strong", "", `Best Fit: ${rec.edition.label} — ${rec.edition.iso}`),
        node("p", "", `${rec.reason} Firmware: ${rec.edition.firmware}.`)
      );
      advisorCard.append(recBanner);

      const edCard = node("article", "content-card");
      edCard.style.marginTop = "12px";
      edCard.append(node("h3", "", "Select Any of the 6 NEXUS OS Editions"));
      const grid = node("div", "theme-preset-grid");
      grid.style.marginTop = "8px";
      EDITIONS.forEach(ed => {
        const isSel = ed.id === selectedEditionId;
        const btn = node("button", `theme-preset-btn${isSel ? " selected" : ""}`, `${ed.label} (${ed.arch}, ${ed.minRamMib}+ MiB)`);
        btn.type = "button";
        btn.dataset.welcomeEdition = ed.id;
        if (typeof btn.setAttribute === "function") btn.setAttribute("aria-pressed", String(isSel));
        grid.append(btn);
      });
      const chosen = EDITIONS.find(e => e.id === selectedEditionId) || EDITIONS[0];
      const details = node("dl", "store-detail-metadata");
      details.style.marginTop = "10px";
      [
        ["ISO Filename", chosen.iso],
        ["Architecture", chosen.arch],
        ["RAM (Min / Rec)", `${chosen.minRamMib} MiB / ${chosen.recRamMib} MiB`],
        ["Boot Firmware", chosen.firmware],
        ["Overview", chosen.notes]
      ].forEach(([k, v]) => details.append(node("dt", "", k), node("dd", "", v)));
      edCard.append(grid, details);

      const joinHint = chosen.arch === "amd64"
        ? `# 0. Reassemble >2 GiB split release parts (if downloaded from GitHub Releases)\nnexus-usb-flash --join-parts --iso ~/Downloads/${chosen.iso} --sha256 ~/Downloads/SHA256SUMS\n\n`
        : "";
      const usbCard = node("article", "content-card");
      usbCard.style.marginTop = "12px";
      usbCard.append(
        node("h3", "", "Safe SHA-256 Verification & USB Flasher"),
        node("p", "", "Download ISOs & SHA256SUMS from GitHub Releases (https://github.com/elrenoremembernado2013-blip/Nexus-OS/releases — use --join-parts for >2 GiB amd64 .iso.part.00/.part.01 downloads), verify the SHA-256 digest, and flash strictly to a removable USB drive (never an internal disk)."),
        node("pre", "note-area", `${joinHint}# 1. Verify ISO checksum\nnexus-usb-flash --verify-iso --iso ~/Downloads/${chosen.iso} --sha256 ~/Downloads/SHA256SUMS\n\n# 2. List removable USB drives safely\nnexus-usb-flash --list-usb\n\n# 3. Preview flash plan (no writes)\nnexus-usb-flash --flash --iso ~/Downloads/${chosen.iso} --device /dev/sdX --dry-run\n\n# 4. Flash to removable USB drive\nsudo nexus-usb-flash --flash --iso ~/Downloads/${chosen.iso} --device /dev/sdX --yes-erase-usb`)
      );

      const copyCmdBtn = node("button", "action-button secondary-button", "Copy Flash Command");
      copyCmdBtn.type = "button";
      copyCmdBtn.dataset.welcomeAction = "copy-flash-cmd";

      const bridgeRow = node("div", "");
      bridgeRow.style.cssText = "display:flex;gap:8px;flex-wrap:wrap;margin-top:10px";
      const scanUsbBtn = node("button", "action-button secondary-button", "Scan Removable USB Drives");
      scanUsbBtn.type = "button";
      scanUsbBtn.dataset.welcomeAction = "scan-usb";
      scanUsbBtn.disabled = !pre.available;

      const isoPathInput = document.createElement("input");
      isoPathInput.type = "text";
      isoPathInput.id = "welcomeIsoPath";
      isoPathInput.placeholder = `Downloads/${chosen.iso} (relative to home)`;
      isoPathInput.value = isoPathValue || `Downloads/${chosen.iso}`;
      isoPathInput.style.cssText = "flex:1;min-width:200px";

      const expectedShaInput = document.createElement("input");
      expectedShaInput.type = "text";
      expectedShaInput.id = "welcomeExpectedSha";
      expectedShaInput.placeholder = "Optional expected 64-char SHA-256 digest from SHA256SUMS";
      expectedShaInput.value = expectedShaValue;
      expectedShaInput.style.cssText = "flex:1;min-width:240px";
      if (typeof expectedShaInput.setAttribute === "function") {
        expectedShaInput.setAttribute("aria-label", "Expected SHA-256 checksum");
      }

      const verifyBtn = node("button", "action-button primary", "Verify ISO SHA-256");
      verifyBtn.type = "button";
      verifyBtn.dataset.welcomeAction = "verify-iso";
      verifyBtn.disabled = !pre.available;
      bridgeRow.append(scanUsbBtn, isoPathInput, expectedShaInput, verifyBtn, copyCmdBtn);
      usbCard.append(bridgeRow);

      if (usbScanResult) {
        const devs = usbScanResult.removable_devices || [];
        const txt = devs.length
          ? devs.map(d => `${d.path} (${d.size_gib} GiB, ${d.transport}${d.model ? `, ${d.model}` : ""})`).join(" | ")
          : `No removable USB drives detected (${usbScanResult.excluded_internal_or_live || 0} internal/live disks safely hidden).`;
        usbCard.append(node("p", "settings-hint", `USB Scan: ${txt}`));
        if (devs.length) {
          const flashRow = node("div", "");
          flashRow.style.cssText = "display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:8px";
          const usbSel = document.createElement("select");
          usbSel.id = "welcomeUsbDevice";
          if (typeof usbSel.setAttribute === "function") usbSel.setAttribute("aria-label", "Target removable USB drive");
          devs.forEach(d => {
            const opt = document.createElement("option");
            opt.value = d.path;
            opt.textContent = `${d.path} (${d.size_gib} GiB ${d.model || d.transport})`;
            usbSel.append(opt);
          });
          usbSel.value = devs.some(d => d.path === selectedUsbDevice) ? selectedUsbDevice : devs[0].path;
          selectedUsbDevice = usbSel.value;
          const eraseLabel = node("label", "settings-hint");
          eraseLabel.style.cssText = "display:inline-flex;gap:6px;align-items:center";
          const eraseBox = document.createElement("input");
          eraseBox.type = "checkbox";
          eraseBox.id = "welcomeUsbEraseConfirm";
          eraseLabel.append(eraseBox, node("span", "", "I understand flashing erases all data on this removable USB drive"));
          const flashBtn = node("button", "action-button primary", "Flash USB (Polkit)");
          flashBtn.type = "button";
          flashBtn.dataset.welcomeAction = "flash-usb";
          flashRow.append(usbSel, eraseLabel, flashBtn);
          usbCard.append(flashRow);
        }
      }
      if (isoVerifyResult) {
        usbCard.append(
          node(
            "p",
            "settings-hint",
            `ISO Check: ${isoVerifyResult.iso} · SHA-256: ${isoVerifyResult.sha256} (${isoVerifyResult.checksum_status})`
          )
        );
      }

      panel.append(advisorCard, edCard, usbCard);
    };

    const draw = () => {
      panel.replaceChildren();
      modeTabs.forEach(t => {
        const selected = t.dataset.welcomeMode === mode;
        t.classList.toggle("active", selected);
        if (typeof t.setAttribute === "function") {
          t.setAttribute("role", "tab");
          t.setAttribute("aria-selected", String(selected));
        }
      });
      if (mode === "firstboot") drawFirstBoot();
      else if (mode === "editions") drawEditionsHub();
      else drawInstaller();
    };

    const onClick = event => {
      const tab = event.target.closest("[data-welcome-mode]");
      if (tab) {
        mode = tab.dataset.welcomeMode;
        draw();
        return;
      }
      const navBtn = event.target.closest("[data-welcome-nav]");
      if (navBtn) {
        const act = navBtn.dataset.welcomeNav;
        if (act === "prev" && stepIndex > 0) stepIndex--;
        else if (act === "next" && stepIndex < FIRSTBOOT_STEPS.length - 1) stepIndex++;
        else if (act === "finish" || act === "skip") {
          writeStorage(FIRSTBOOT_KEY, "true");
          setStatus(act === "skip" ? "First-boot setup skipped. Reopen NEXUS Welcome anytime." : "First-boot setup completed.");
        }
        draw();
        return;
      }
      const themeBtn = event.target.closest("[data-welcome-theme]");
      if (themeBtn) {
        context.desktopShell?.setThemePreset?.(themeBtn.dataset.welcomeTheme, true);
        root.querySelectorAll("[data-welcome-theme]").forEach(b => {
          const isSel = b === themeBtn;
          b.classList.toggle("selected", isSel);
          b.setAttribute("aria-pressed", String(isSel));
        });
        setStatus(`Selected theme preset: ${themeBtn.dataset.welcomeTheme}`);
        return;
      }
      const wpBtn = event.target.closest("[data-welcome-wallpaper]");
      if (wpBtn) {
        context.desktopShell?.setDesktopWallpaper?.(wpBtn.dataset.welcomeWallpaper, true);
        root.querySelectorAll("[data-welcome-wallpaper]").forEach(b => {
          const isSel = b === wpBtn;
          b.classList.toggle("selected", isSel);
          b.setAttribute("aria-pressed", String(isSel));
        });
        setStatus(`Applied wallpaper: ${wpBtn.dataset.welcomeWallpaper}`);
        return;
      }
      const launchBtn = event.target.closest("[data-welcome-launch]");
      if (launchBtn) {
        context.launchApp?.(launchBtn.dataset.welcomeLaunch);
        return;
      }
      const edBtn = event.target.closest("[data-welcome-edition]");
      if (edBtn) {
        selectedEditionId = edBtn.dataset.welcomeEdition;
        draw();
        setStatus(`Selected edition: ${selectedEditionId}`);
        return;
      }
      const actionBtn = event.target.closest("[data-welcome-action]");
      if (actionBtn) {
        const wAct = actionBtn.dataset.welcomeAction;
        if (wAct === "match-edition") {
          const aEl = root.querySelector("#welcomeAdvArch");
          const rEl = root.querySelector("#welcomeAdvRam");
          const fEl = root.querySelector("#welcomeAdvFw");
          if (aEl) advisorInput.arch = aEl.value;
          if (rEl) advisorInput.ramMib = Number(rEl.value) || 2048;
          if (fEl) advisorInput.firmware = fEl.value;
          const matched = recommendEdition(advisorInput);
          selectedEditionId = matched.edition.id;
          isoPathValue = "";
          draw();
          setStatus(`Matched best edition: ${matched.edition.label}`);
          return;
        }
        if (wAct === "copy-flash-cmd") {
          const chosen = EDITIONS.find(e => e.id === selectedEditionId) || EDITIONS[0];
          const cmd = `sudo nexus-usb-flash --flash --iso ~/Downloads/${chosen.iso} --device /dev/sdX --sha256 ~/Downloads/SHA256SUMS --yes-erase-usb`;
          navigator?.clipboard?.writeText?.(cmd).catch(() => {});
          setStatus(`Copied flash command for ${chosen.iso} to clipboard.`);
          return;
        }
        if (wAct === "scan-usb") {
          isoPathValue = root.querySelector("#welcomeIsoPath")?.value?.trim() || isoPathValue;
          expectedShaValue = root.querySelector("#welcomeExpectedSha")?.value?.trim() || expectedShaValue;
          try {
            const res = window.NexusNativeServices.call("installer", "listUsb");
            if (res && typeof res.then === "function") {
              setStatus("Scanning removable USB drives…");
              res.then(data => {
                usbScanResult = data;
                draw();
                setStatus("USB removable drive scan complete.");
              }).catch(err => setStatus(err?.message || "USB scan failed.", true));
            } else {
              usbScanResult = res;
              draw();
            }
          } catch (err) {
            setStatus(err?.message || "USB scan unavailable.", true);
          }
          return;
        }
        if (wAct === "verify-iso") {
          const p = root.querySelector("#welcomeIsoPath")?.value?.trim() || "";
          const expectedSha = root.querySelector("#welcomeExpectedSha")?.value?.trim() || "";
          isoPathValue = p;
          expectedShaValue = expectedSha;
          const curUsb = root.querySelector("#welcomeUsbDevice")?.value?.trim() || "";
          if (curUsb) selectedUsbDevice = curUsb;
          if (!p) {
            setStatus("Enter a relative path inside your home folder (e.g. Downloads/nexus-os-12-lite-i386.iso).", true);
            return;
          }
          if (expectedSha && !/^[0-9a-fA-F]{64}$/.test(expectedSha)) {
            setStatus("Expected SHA-256 must be exactly 64 hexadecimal characters.", true);
            return;
          }
          try {
            const res = window.NexusNativeServices.call("installer", "verifyIso", p, expectedSha);
            if (res && typeof res.then === "function") {
              setStatus("Computing ISO SHA-256 checksum…");
              res.then(data => {
                isoVerifyResult = data;
                draw();
                const mismatch = data?.checksum_status === "mismatch";
                setStatus(
                  mismatch
                    ? `SHA-256 MISMATCH for ${data.iso} — do NOT flash this file!`
                    : `Verified SHA-256 for ${data.iso} (${data.checksum_status})`,
                  mismatch
                );
              }).catch(err => setStatus(err?.message || "ISO checksum verification failed.", true));
            } else {
              isoVerifyResult = res;
              draw();
              if (res?.checksum_status === "mismatch") {
                setStatus(`SHA-256 MISMATCH for ${res.iso} — do NOT flash this file!`, true);
              }
            }
          } catch (err) {
            setStatus(err?.message || "ISO checksum verification unavailable.", true);
          }
          return;
        }
        if (wAct === "flash-usb") {
          const confirmed = Boolean(root.querySelector("#welcomeUsbEraseConfirm")?.checked);
          const device = root.querySelector("#welcomeUsbDevice")?.value?.trim() || "";
          const isoPath = root.querySelector("#welcomeIsoPath")?.value?.trim() || "";
          const expectedSha = root.querySelector("#welcomeExpectedSha")?.value?.trim() || "";
          isoPathValue = isoPath;
          expectedShaValue = expectedSha;
          if (device) selectedUsbDevice = device;
          if (isoVerifyResult?.checksum_status === "mismatch") {
            setStatus("Refusing to flash: ISO SHA-256 checksum mismatch detected.", true);
            return;
          }
          if (expectedSha && !/^[0-9a-fA-F]{64}$/.test(expectedSha)) {
            setStatus("Expected SHA-256 must be exactly 64 hexadecimal characters.", true);
            return;
          }
          if (!confirmed || !device || !isoPath) {
            setStatus("Select a removable USB drive, confirm erase, and enter your ISO path inside home.", true);
            return;
          }
          try {
            const sha = expectedSha || isoVerifyResult?.sha256 || "";
            const res = window.NexusNativeServices.call("installer", "flashUsb", { path: isoPath, device, sha256: sha, confirm: true });
            if (res && typeof res.then === "function") {
              setStatus(`Flashing ${isoPath} to ${device} via Polkit…`);
              res.then(data => setStatus(data?.message || `Flashed ${isoPath} to ${device}.`))
                .catch(err => setStatus(err?.message || "USB flash failed.", true));
            } else {
              setStatus(res?.message || `Flashed ${isoPath} to ${device}.`);
            }
          } catch (err) {
            setStatus(err?.message || "USB flash unavailable.", true);
          }
          return;
        }
        if (wAct === "launch-ubiquity") {
          const confirmed = Boolean(root.querySelector("#installerDestructiveConfirm")?.checked);
          if (!confirmed) {
            setStatus("Please confirm that you understand disk changes in Ubiquity are irreversible.", true);
            return;
          }
          try {
            const res = window.NexusNativeServices.call("installer", "launch");
            setStatus(res?.message || "Launched Ubiquity installer.");
          } catch (err) {
            setStatus(err?.message || "Could not launch Ubiquity installer.", true);
          }
        }
      }
    };

    root.addEventListener("click", onClick);
    draw();
    return () => root.removeEventListener("click", onClick);
  }

  window.NexusAppRegistry.register({ id: "welcome", name: "Welcome & Installer", render, mount });
})();
