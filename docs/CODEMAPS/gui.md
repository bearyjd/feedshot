<!-- Generated: 2026-12-23 | Files scanned: 53 | Token estimate: ~850 -->
<!-- AUTO-GENERATED -->
# Desktop app (src/fastfoto_linux/gui/)

Three layers; only `qt/` imports PySide6 (excluded from the main coverage run, tested in the `gui (fedora)` CI job).

## Plain Python (gui/*.py, no Qt)
- `state.py`: `Mode` (PHOTOS, DOCUMENTS), `State`, `transition`, `can_transition`, `is_busy`, `can_cancel`, `final_state`
- `controller.py:Controller`: page state, folder, banner, scanner check; `set_mode`; owns the two sides
- `worker.py:Worker` (one job thread: `check`, `scan`, `scan_documents`, `process_kept`, `cancel`) reports through `WorkerSink`
- `waker.py:Waker`: says hello early on a thread of its own (not a `Worker` job); scanner jobs take the scanner with `Waker.hold`, so the two never overlap; `WakeReport` reaches the controller through `WorkerSink.on_wake`. `starttimes.py:StartTimes`: seconds per step for the settings page
- `modes.py`: `ModeSide` protocol, `PhotosSide`, `View`, `WorkerPort`; `docside.py:DocumentsSide`
- Export preset field: `form.py:preset_of` (shared by both forms and prefs); Edit is enabled for PNG originals (`photoeditside.eligibility`; the editor accepts 8-bit RGB PNG via `photo_edits/png_guard.py`).
- Forms/validation: `form.py:ScanForm`, `docform.py:DocumentForm`, `validate_document_form`, `to_document_settings`
- Text/banners: `report.py` (`Banner`, `result_banner`, `error_banner`), `docreport.py`
- Items: `photos.py:PhotoItem`, `documents.py:DocumentItem`; `prefs.py` (load/save forms and mode, JSON in user config); `doctools.py` (Documents-mode seams the tests replace)
- Document review: `review.py` (state), `reviewside.py` (lifecycle), `reviewjobs.py` (worker jobs), `reviewcrop.py`, `reviewdeskew.py`, `reviewdelete.py` (delete saved originals), `reviewnames.py`
- Photo editor: `photoeditside.py` (lifecycle), `photoeditjobs.py`, `photoeditgeometry.py`, `photoeditaspect.py`/`photoeditaspectactions.py`, `photoeditcolor.py`, `photoeditpresets.py`, `photoeditcoords.py`
- Scanner power: `power.py`, `power_recovery.py`

## Qt bridge (gui/qt/)
- `app.py:main` (engine, Kirigami check, signal handling, `watch_return` for the wake after a break, error dialog); `bridge.py:Bridge(QObject)` exposes controller to QML
- `list_model.py` (shared base of the list models), `photos_model.py`, `documents_model.py:DocumentsModel`, `review_model.py`, `documents_view.py:DocumentsView`
- `translation.py`: loads the packaged `.qm` of the chosen interface language (allowlist, size limit, English on any failure); `translate_message` for Python text. Plain-Python side: `gui/i18n.py` (languages, `QT_TRANSLATE_NOOP`), catalogs in `gui/translations/`, workflow in `docs/translating.md`
- `messages.py`: Qt message filter (`install_message_filter`, `filtering_handler`, `is_known_noise`) drops known harmless Qt warnings, passes the rest through
- `review_view.py`, `review_deskew_view.py`; `photo_edit_view.py`, `photo_color_view.py`, `photo_aspect_view.py`; `power_view.py`, `languages_view.py`; `slotargs.py` (strict arguments of destructive slots)

## QML (gui/qml/)
`Main.qml` (Kirigami.ApplicationWindow, `pageStack.initialPage: ScanPage`) -> `ScanPage.qml`; `ModeSwitch.qml`; `FormPanel.qml` / `DocumentFormPanel.qml` (with the shared `FormCheckBox.qml` and `ErrorLabel.qml`); `DocumentsView.qml` (saved PDFs). `ScanPage` is the one screen: strip, large view, side panel with one primary button. Strip: `ReviewStrip.qml` (`ReviewCell.qml`) or `PhotoStrip.qml` (`PhotoCell.qml`); large view: `PageView.qml` or `PhotoView.qml`; panel in review: `ReviewPanel.qml`. Photo editor: `PhotoEditPage.qml`, `PhotoEditCanvas.qml`, `Photo{Tone,WhiteBalance,Detail,Geometry}Controls.qml` (the first three use `PhotoSlider.qml`). Also `ScannerSettingsPage.qml` (with `StartTimes.qml`), `OcrLanguagePicker.qml`.

## State machine
IDLE -> CHECKING -> READY | NO_SCANNER; READY -> SCANNING -> PROCESSING -> DONE; SCANNING|PROCESSING -> CANCELLING -> CANCELLED|DONE; any run may end FAILED. Kept pages of a cancelled/failed scan can go straight to PROCESSING. Table: `state.py:_TRANSITIONS`.

## Photos vs Documents wiring
- `Controller.set_mode` swaps the active side (`PhotosSide` / `DocumentsSide`) and saves the mode; blocked while busy (`ActionBlockedError`).
- The shared folder belongs to the Photos form in both modes.
- `ScanPage.qml` switches panels and results with `bridge.mode === "photos" | "documents"`.
- Documents scans run `Worker.scan_documents` -> `session.run_document_session`; Photos run `Worker.scan` -> `session.run_session`.
<!-- /AUTO-GENERATED -->
