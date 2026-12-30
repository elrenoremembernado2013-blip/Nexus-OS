(() => {
  "use strict";

  const APP_REQUIREMENTS = Object.freeze({
    "firefox-linux": { minRamMib: 1024, recommendedRamMib: 2048, note: "Modern multi-tab browsing is memory-intensive; tab count and websites change demand." },
    "libreoffice-linux": { minRamMib: 1024, recommendedRamMib: 2048, note: "Large documents and spreadsheets need more memory." },
    "notepadpp-win": { minRamMib: 2048, recommendedRamMib: 4096, note: "Planning estimate for a Wine session; the specific application version and prefix affect demand." },
    "steam-proton-games": { minRamMib: 4096, recommendedRamMib: 8192, note: "Game requirements vary widely; GPU, drivers and each game's own requirements also apply." },
    "fdroid-android": { minRamMib: 3584, recommendedRamMib: 4096, note: "Waydroid is a containerized Android environment and is not suitable for low-memory tiers." },
    "bottles-win": { minRamMib: 4096, recommendedRamMib: 8192, note: "Bottles/Wine prefixes and Windows applications have workload-dependent memory use." },
    "dosbox-legacy": { minRamMib: 512, recommendedRamMib: 1024, note: "Simple DOS workloads only; emulated software may need more." },
    "java-desktop": { minRamMib: 1024, recommendedRamMib: 2048, note: "JVM heap settings and the individual Java application determine actual use." }
  });

  function normalizeArch(value) {
    const arch = String(value || "").toLowerCase();
    if (["amd64", "x86_64", "x64"].includes(arch)) return "amd64";
    if (["arm64", "aarch64"].includes(arch)) return "arm64";
    if (["i386", "i486", "i586", "i686", "x86"].includes(arch)) return "i386";
    return arch || "unknown";
  }

  function selectProfile(memoryMib, machine = "unknown", dpkgArch = "") {
    const ram = Number(memoryMib);
    const arch = normalizeArch(dpkgArch || machine);
    const validRam = Number.isFinite(ram) && ram > 0;
    let id = "unknown";
    let name = "Hardware profile unavailable";
    let edition = "Unknown";
    let desktop = "Unknown";
    let guidance = "Read-only host memory and architecture data are required before recommending an edition.";

    if (validRam && ram < 448) {
      id = "below-minimum";
      name = "Below the current NEXUS memory floor";
      guidance = "The current NEXUS graphical editions target at least 512 MiB installed RAM; systems reporting less usable memory need separate evaluation.";
    } else if (validRam && ram < 768) {
      id = "ultra-light";
      name = "NEXUS Flagship · Ultra-light";
      desktop = "Openbox / minimal LXQt";
      edition = arch === "i386" ? "lite-i386" : arch === "arm64" ? "lite-arm64" : "lite or lite-lxqt";
      guidance = "Core desktop, launcher and lightweight local tools. Modern browsing, Wine, Steam, Waydroid and creator workloads are outside this tier.";
    } else if (validRam && ram < 1024) {
      id = "lightweight";
      name = "NEXUS Flagship · Lightweight";
      desktop = "Openbox / LXQt";
      edition = arch === "i386" ? "lite-i386" : arch === "arm64" ? "lite-arm64" : "lite-lxqt";
      guidance = "Light desktop and local applications; keep browsers and optional runtimes limited.";
    } else if (validRam && ram < 2048) {
      id = "balanced-lite";
      name = "NEXUS Flagship · Balanced Lite";
      desktop = "LXQt / Openbox";
      edition = arch === "i386" ? "lite-i386" : arch === "arm64" ? "lite-arm64" : "lite-lxqt";
      guidance = "A broader lightweight desktop is possible, but multiple large applications will be constrained.";
    } else if (validRam && ram < 4096) {
      id = "desktop";
      name = "NEXUS Flagship · Desktop";
      desktop = "Xfce";
      edition = arch === "i386" ? "lite-i386" : arch === "arm64" ? "lite-arm64" : "xfce";
      guidance = "General desktop use is practical; heavy creative and gaming workloads remain application- and GPU-dependent.";
    } else if (validRam && ram < 8192) {
      id = "full";
      name = "NEXUS Flagship · Full";
      desktop = "Cinnamon / Xfce";
      edition = arch === "i386" ? "lite-i386" : arch === "arm64" ? "lite-arm64" : "cinnamon or xfce";
      guidance = "Full desktop and broader software ecosystem. Large projects may still need more memory.";
    } else if (validRam) {
      id = "creator";
      name = "NEXUS Flagship · Creator";
      desktop = "Cinnamon";
      edition = arch === "i386" ? "lite-i386" : arch === "arm64" ? "lite-arm64" : "cinnamon";
      guidance = "Creator and development workloads become more practical; GPU, CPU, storage and per-app requirements still apply.";
    }

    return Object.freeze({ id, name, ramMib: validRam ? Math.round(ram) : null, arch, edition, desktop, guidance });
  }

  function assessApplication(application, hostStatus) {
    const item = application && typeof application === "object" ? application : {};
    const host = hostStatus?.host || null;
    const baseStatus = item.status || "Not tested";
    const result = {
      status: baseStatus,
      resourceFit: "Unknown",
      minimumRamMib: null,
      recommendedRamMib: null,
      reason: "No verified resource requirement is recorded for this application.",
      basis: "Unknown / unverified"
    };
    if (!host) {
      result.status = "Not tested";
      result.reason = "Host architecture and physical RAM are unavailable; connect the native host probe.";
      return result;
    }

    const hostArch = normalizeArch(host.dpkg_arch || host.machine);
    const supportedList = Array.isArray(item.arch) ? item.arch : (Array.isArray(item.compatibilityArch) ? item.compatibilityArch : []);
    const supported = supportedList.map(normalizeArch);
    if (supported.length && !supported.includes(hostArch)) {
      result.status = "Unsupported";
      result.resourceFit = "Architecture mismatch";
      result.reason = `This application catalogue entry does not list ${hostArch} as a supported host architecture.`;
      result.basis = "Architecture metadata";
      return result;
    }
    if (baseStatus === "Unsupported") {
      result.status = "Unsupported";
      result.resourceFit = "Unsupported";
      result.reason = item.limitations || "The application is marked unsupported by its compatibility entry.";
      result.basis = item.tested || "Catalogue classification";
      return result;
    }

    const req = APP_REQUIREMENTS[item.compatibilityProfileId || item.id] || null;
    const ram = Number(host.mem_total_mib);
    if (!req || !Number.isFinite(ram) || ram <= 0) {
      result.status = baseStatus;
      result.resourceFit = "Unknown";
      result.reason = "No reliable application-specific RAM estimate is available; do not infer compatibility from the OS edition alone.";
      return result;
    }

    result.minimumRamMib = req.minRamMib;
    result.recommendedRamMib = req.recommendedRamMib;
    result.basis = "NEXUS planning estimate, not a vendor minimum or benchmark";
    if (ram < req.minRamMib) {
      result.status = "Needs more resources";
      result.resourceFit = "Below planning minimum";
      result.reason = `Host has ${Math.round(ram)} MiB; this workload is budgeted from ${req.minRamMib} MiB. ${req.note}`;
    } else if (ram < req.recommendedRamMib) {
      result.status = "Compatible with limits";
      result.resourceFit = "Below recommended";
      result.reason = `Host has ${Math.round(ram)} MiB; the NEXUS recommendation is ${req.recommendedRamMib} MiB. ${req.note}`;
    } else {
      result.status = baseStatus;
      result.resourceFit = "Meets planning target";
      result.reason = `Host has ${Math.round(ram)} MiB and meets the NEXUS planning target. ${req.note}`;
    }
    return result;
  }

  window.NexusCompatibilityPolicy = Object.freeze({
    APP_REQUIREMENTS,
    normalizeArch,
    selectProfile,
    assessApplication
  });
})();
