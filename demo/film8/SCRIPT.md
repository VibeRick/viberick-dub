# VibeRick Dub — finale film (v8). Target 3:40, hard cap 3:58.

Order: Intro (27 s, original and dub audio only) · Problem · Agent · [live app capture] · Self-check · Timing ·
[line edit and result capture] · Architecture · Close. Narration: Jaeho's consented cloned voice, English.

## Narration

P — That was me, in sixteen languages. I recorded one of them. Dubbing a video used to take a studio: a translator, voice actors, a director. Twenty to two hundred dollars a minute, for every single language. So most creators never do it.

B — VibeRick Dub gives that whole team's job to one agent, built on Gemini.

A — And it checks its own work. Gemini listens to every line it just spoke. Here, it heard the word amazed, where the script said made. So it rewrote the line, spoke it again, listened again, and passed it. Here, the meaning was wrong, and it caught that too. Whatever it can't fix, it flags for a human.

T — Timing is where dubs fall apart. So the agent never speeds a voice up. It rewrites the sentence until it fits, and it pauses where I paused. On our test, the dub overlaps the original speech more closely than professional human dubs do.

M — Conversations work too. Gemini hears who is speaking, and casts a different voice for each person. These two hosts are not cloned. Only a creator who gives consent is.

S — And the music stays. The agent lifts the voices off the soundtrack, dubs them, and lays them back over the original music.

G — It all runs on Google Cloud. Firebase hosts the studio. Cloud Run starts one job per video, and costs nothing when idle. Firestore streams every decision the agent makes. Gemini listens, translates, speaks and checks, for under ten cents a dubbed minute.

C — You make the video. VibeRick Dub takes it to the world.
