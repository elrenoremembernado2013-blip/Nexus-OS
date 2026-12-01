2026-12-01 run 46649991391
Failure: vm_installer_launch
Evidence: Ubiquity process starts and launcher verification succeeds, but real_window_mapped remains false.
Root-cause hypothesis: Ubiquity window detection is overly narrow and may miss valid GTK windows during Cinnamon startup under TCG.
