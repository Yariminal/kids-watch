# Kids Watch

A bar control for this laptop. It keeps a screen-time clock and checks the YouTube video that is playing. Both keep going when the panel is closed.

Install by copying this folder to `~/.config/omarchy/plugins/kids.watch`, copying `systemd/user/kids-watch.service` to `~/.config/systemd/user/`, then running `systemctl --user daemon-reload`, `systemctl --user enable --now kids-watch.service`, and `omarchy plugin enable kids.watch --section centerEnd`. The decision model is separate: `~/.local/share/kids-watch/models/qwen2.5-0.5b-instruct-q4_k_m.gguf`.

Click the timer beside the clock.

1. Set a parent PIN. Nothing locks before that.
2. Add each kid and their age. Videos are judged for the youngest age, unless you switch that.
3. Screen time is one shared daily limit. With two or more kids, it is also split into turns.
4. "Done for now" hands the laptop to the next kid. Adding time, changing ages, and allowing a video need the PIN.

A new YouTube video is paused as soon as it starts. The check reads its English captions, then a small model on this computer answers yes or no for the age you entered. If the video is ok, it continues. If it is not, it stays paused. Captions come from YouTube, because the video is already streaming. The decision does not leave the laptop. A video with no captions is judged from its title. Obvious words are blocked even when the model is still thinking. A parent can allow a single video from the panel.

While a video is checking, or any time from Learning games, a kid can play short math or reading rounds. Finishing a round adds time to a separate earned-watch counter (not the parent bonus, and not the wait itself). That earned time extends the daily allowance, up to 30 minutes per day. Reading aloud uses Whisper when `whisper` / `whisper-cli` is on the PATH (or the `whisper` Python module); scoring is forgiving for accents and partial matches.

A forgotten PIN can be cleared by deleting `~/.config/kids-watch/config.json`. A kid who can open a terminal can also stop the background service. The panel is there so that does not have to be the normal way.
