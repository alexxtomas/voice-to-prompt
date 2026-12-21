# Ship Voice to Prompt

1. Target `main`. Run the [checks for the affected platform](../../CONTRIBUTING.md) and review the diff. For microphone recovery on a Mac with a cached model, run the following from the checkout. The test substitutes a stalled input and sends Option only to an offscreen app.

   ```sh
   QT_QPA_PLATFORM=offscreen HF_HUB_OFFLINE=1 PYTHONPATH=tests/stalled_input \
     .venv/bin/python -u -m tests.mac_recovery
   ```

   Expect a pass after both open and close stall.
2. Check the pull request for required checks and approvals. Squash the reviewed head into `main`. The [installer](../../install.sh) downloads that branch. Existing installations require a separate update.
3. For an authorized Mac update, save needed session transcripts, quit the app and [rebuild from the merged commit](../maintenance.md#rebuild-the-mac-launcher). Keep the signing team. Run `bash tests/mac_install.sh` and compare the installed Python files under `~/Applications/Voice to Prompt.app/Contents/Resources/voice_to_prompt` with that commit.
4. Launch the signed app. Check repeated shortcut recordings and cancellation. If verification fails, reinstall the previous verified commit with the same signing identity and repeat the checks.
