# Kids Watch

A bar control for this laptop. It keeps a screen-time clock and checks the YouTube video that is playing. Both keep going when the panel is closed.

Install by copying this folder to `~/.config/omarchy/plugins/kids.watch`, copying `systemd/user/kids-watch.service` to `~/.config/systemd/user/`, then running `systemctl --user daemon-reload`, `systemctl --user enable --now kids-watch.service`, and `omarchy plugin enable kids.watch --section centerEnd`. The decision model is separate: `~/.local/share/kids-watch/models/qwen2.5-0.5b-instruct-q4_k_m.gguf`.

Click the timer beside the clock.

1. Set a parent PIN. Nothing locks before that.
2. Add each kid and their age. Videos are judged for the youngest age, unless you switch that.
3. Screen time is one shared daily limit. With two or more kids, it is also split into turns.
4. "Done for now" hands the laptop to the next kid. Adding time, changing ages, and allowing a video need the PIN.
5. Each kid gets a board-game piece: a pawn, a ball, a racing car and so on. It shows whose turn it is and who is next. A parent can change it.

A turn ending is not the day ending. When a turn runs out, a box covers the screen. It says whose turn is over and asks for the password. The password is the parent PIN. The next kid's clock starts when the password is entered, and nobody's time runs while the box is up. Any video pauses. Pressing Escape five times closes the box, so a parent is not stuck. The screen does not mention that shortcut. When the day's time runs out, the laptop shows the real lock screen and keeps locking until a parent adds time. "Lock between turns" in the parent controls turns the password box off. "Done for now" still hands over without the box.

A new YouTube video is paused as soon as it starts. Each video sends a notification when the check starts, and again when it is ok or not for this age. Leaving the video, or closing YouTube, clears the paused line. A question box gives the kid questions while the check runs, then shows OK or NOK. The questions use a level saved on that kid. An easy run asks if they want a harder one. If they cannot answer, the next question is easier, and one or two misses stay where they are. Ages 3 to 5 get pictures and numbers, because those questions do not need reading. Older kids get short questions and sums. Each video starts at a different place in that list. A wrong answer does not decide the video, and this box does not add watch time. The check reads the English captions, and a small model on this computer answers yes or no for the age you entered. If the video is ok, it continues. If it is not, it stays paused. Captions come from YouTube, because the video is already streaming. The decision does not leave the laptop. A video with no captions is judged from its title. Obvious words are blocked even when the model is still thinking. A parent can allow a single video from the panel.

While a video is checking, or any time from Learning games, a kid can play short math or reading rounds. Finishing a round adds time to a separate earned-watch counter (not the parent bonus, and not the wait itself). That earned time extends the daily allowance, up to 30 minutes per day. Reading aloud uses Omarchy's dictation app, which is Superwhisper unless another one is chosen under Setup > Defaults > Dictation. Scoring is forgiving for accents and partial matches.

Questions and stories follow that kid's level, starting from their age: counting at 4, times tables at 8, percentages at 12, equations at 14. Three first-try wins in a row move that kid up a year, to at most three years above their age. A round that takes three or more misses moves them down a year, to at most two below. Harder rounds earn more time. Math and reading are tracked apart, and the last few questions are not asked again.

A forgotten PIN can be cleared by deleting `~/.config/kids-watch/config.json`. A kid who can open a terminal can also stop the background service. The panel is there so that does not have to be the normal way.
