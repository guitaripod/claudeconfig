---
name: kaiku
description: Turn what this session just built into a finished vertical video and let it go out by itself. Kaiku films the feature, this session checks the film against what was really built, and the queue posts it on every connected platform at the best hour, once the version that has it is in the store. Use for "/kaiku", "kaiku this", "make a video of what we did", "queue this up", or at the end of a coding session whose result can be seen.
argument-hint: "[what to show, a video id to queue, or nothing for what this session built]"
---

# kaiku: from a finished session to a queued video

This session knows what nobody else does: what was built, why, how it is reached, which finger does what and which launch argument opens it. That knowledge is gone tomorrow. Put it into a plan, have it filmed, check the film, queue it. `/kaiku` is Marcus's word for all of that, posting included, so ask nothing on the way.

`scripts/kaiku-film` beside this file does all the talking with Kaiku, from arch and from the mac. Run it without arguments for its commands.

With a video id as argument, skip to "Check". With words as argument, they say what to show; everything else holds.

## 1. Pick what to show
- Look at what the session really changed (`git log`, the diff, its own test shots), not at what was asked at the start.
- One film is about one thing that a stranger sees within two seconds and wants. Take the thing itself, never the settings page that switches it on.
- Several separate things that each stand alone get a film each, three at most, the best first. Parts of one thing are one film.
- Nothing to see (a crash fix, speed, a server, words in a store listing)? Say so in one sentence and stop. A weak film costs an account more than no film.
- Check that it is not there already: `kaiku-film queued`, and `curl -s 127.0.0.1:4120/api/shelf` on arch for all videos.

## 2. See that it can be filmed
- Kaiku builds the app from `origin/master` on the mac. The feature has to be pushed there first.
- It is filmed in the app's demo mode with made-up content. If the demo does not reach the feature, or shows real data of Marcus's, mend that in the app first and push it.
- How each app is staged is in `[filming.notes]` of `~/dotfiles/home/.config/kaiku/config.toml` on arch. What this session learned that holds for every later film of the app (a launch argument, a gesture that has to be held longer) goes in there, in its own commit. That repo is public.
- No build and no simulator test on the mac while Kaiku films: dropped frames make it film again.

## 3. Write the wish and the plan
The wish is one sentence with the app, the feature and the devices in it, 300 letters at most. The plan is a text file, 4000 letters at most, in this form:

```
Devices: iPhone and iPad
Look: dark, held upright
Told as: climb
First words: Your thumb is the scrub bar

Getting there: start with env CRUCIBLE_DEMO=pro; the film plays 3 s after the start.

Opens on: the most striking moment of all, already moving.

1. Who does what here, for a stranger (5 s)
Fingers: where they land, what they do, how long they hold
Seen: what changes on the screen, and what that means for whoever uses it
Read: the words on the app's own screen without which one misses the point, a dozen at most; leave the line out when the picture says it

2. ...

Ends on: a picture that leads back into the first one.
Keep out: settings; paywall; anything that is not in the app yet
```

- `Told as` is circle, climb, countdown, riddle or pocket. Leave the line out unless one clearly suits the feature: Kaiku then takes the one it used longest ago, so that films do not all go the same way.
- A stranger sees it once, small and without sound, and has to be able to say afterwards what happened. Every part is shown whole, as fast as life and in the order you write them, so its seconds are all the time people get: one to read its name, then what happens, then one or two to see what came of it.
- 3 to 5 parts of 3 to 7 seconds, 15 to 35 seconds in all, that tell one thing from its beginning to its end. The best comes last, with 5 to 8 seconds, of which the last 2 are at rest. When it does not fit, leave a part out and never shorten one.
- Part names are the only explanation there is: 3 to 7 words, 44 letters at most, who does what. "Opus says no" explains nothing, "A second AI checks the first one" does. First words of at most 56 letters.
- Something new happens in every part. Take what people who use such an app every day would envy. Show every device the feature was built for.
- Write gestures as they are in the code, with durations and distances. That is what a director without this session gets wrong.
- Every claim is true in the build. No number from a demo counts as real, nothing about how quick or easy it is, no other person's brand or face.

## 4. Film it
```
kaiku-film start plan.txt "the wish"
kaiku-film wait <id>
```
Whoever he chose in the studio films it (`kaiku director` on arch lists them). Name another one after the wish, such as `opus`, when he says so, or when a film of a local model missed twice.
It takes 15 to 25 minutes for one device and longer for more. Run `wait` in the background with a timeout of two hours, so that the session is woken when it ends. Films are made one after another. When it goes wrong, read the reason, mend the plan and start again.

## 5. Check
`kaiku-film get <id>` brings the film, a sheet of its frames and all words. Look at the sheet, and at single frames in full size where text or the feature itself matters. It passes when:
- the feature is there, works as it was built, and is the first thing one sees
- it can be followed: `kaiku pace <id>` on arch finds nothing, and somebody who has never seen the app could retell every part from its frames and its name
- no real name, address, computer, account, balance or half-loaded screen is in it
- the opening line and every caption say what is true, in the first person singular, and name nothing the app does not do
- it is not the same film again as one that waits already

Wrong words: `kaiku-film words <id> '{"hook": "..."}'`, or `'{"text": ["tiktok", "..."]}'` for one platform. Change `steps` and `closing` after `best`, never before. Wrong pictures: `kaiku-film again <id> "what has to be different"`, then wait and check once more. After two films that miss, stop and say what is in the way instead of queueing a bad one.

Wrong look: `kaiku-film words <id> '{"camera": "another"}'` flies the camera another way, `'{"scenery": "orbit"}'` takes the film somewhere else (flat, lake, city, orbit, wall, studio) and `'{"music": "<id>"}'` gives it another song of `curl -s 127.0.0.1:4120/api/music`. A queued film keeps its place and its times through all of these, and through `again`.

## 6. Queue it
```
kaiku-film queue <id> <version>
```
- The version is the one that brings the feature to the store. Compare what the store has with what `origin/master` will ship: a feature from today is almost never out yet. Only leave the version away when the store has it today, or for an app that is in no store (Libra).
- The gate reads the version of the iPhone app. For something that is only on the Mac or the Apple TV, look at that store page yourself; while it is not out there, name the next iPhone version that ships with it.
- `--first` only when he says so. Never press "Post now", never set times by hand: which film goes when is the local writer's decision and the hour is calculated, from how each platform behaves and how his posts did.
- End no turn with a film that is finished, good and not queued.

## 7. Tell him
In this order and nothing else: the film's path bare on its own line, its opening line, when it goes out and where or which version it waits for, and one line when something stands in the way (a platform that is not connected, a queue that is paused).
