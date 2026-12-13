---
name: announce
description: Write Marcus's X announcement for an app release, from a one-post update to a launch thread like Tailscode 2.0. It covers what the app is, one claim per feature with media, ready to post or schedule. Use for "announce", "launch thread", "release post", "tweet the update", or any app release that should reach X.
---

# announce: an app release on X

The output is a folder he can post from without editing: `marketing/announce-<version>/` in the app's repo, with `thread.md` (each post's text, its image and alt text, plus the posting time) and the images. The reach rules (gates, link placement, timing, no repeated or AI-sounding text) are in the `x-reach` skill. Run its gates on every post.

## Size the announcement
- **Point release, one fix or feature:** one post with one image, or no post at all. Don't announce fixes on their own.
- **Minor release, a few features:** one post that leads with the biggest change and shows two images.
- **Major or first release:** a thread of 6 to 9 posts that introduces the whole app as if it were new, not only what changed. Use one post per pillar of the store description, in the description's order.

## Write it
- The story comes from how Marcus actually uses the app, not from the store listing; the thread doesn't have to follow the store. Read his own use first: session prompts, the app's data, the journal. Count it, and lead with a real number and his real requests, shortened. For Tailscode that means the Claude Code transcripts started through it on both machines (`~/.claude/projects/*agentapi-workdir*`): building apps, but also running his PC and games, media chores, and screenshots sent as questions.
- Features, facts and prices come from the store description and What's New for this version (`store/metadata/*/version/<v>/en-US.json`) and `store/products.json`, checked against the build. Never write a claim the build doesn't make.
- Post 1 must make sense alone: why the app exists, in his voice ("I built…"), then what it has become for him. If someone only reads this post, they should still get the app.
- Every post after that covers one pillar. Name what it does as a verb plus an outcome, then give at most two supporting facts. Stay under 280 characters, counting a URL as 23, so the post works without Premium. Check the counts with a script.
- Every claim is genuine: something Marcus does himself, in his voice. Never sell a feature he doesn't use (Tailscode's approvals: he runs without them), and keep cards that center one out of the thread. Write the way his own posts of the last 30 days read (`unrager user guitaripod -n 400 --max-pages 25 --json`): for 2026-12 that was lowercase, a median of 65 characters, no marketing words.
- Price and the link go in the last post only, as the store's own URL (`apps.apple.com/app/id…`). Use no other links, no hashtags, no @-mentions and no em dashes. Write in the first person singular.
- Don't use the same opening, structure or sign-off as his last announcement, because repeated text gets marked as copypasta.

## Media
- Use the current store set (`store/shots/<device>/en-US/`), which is already framed and captioned, so the release and the post tell one story. Every post except the last gets one card. Give each card alt text.
- `scripts/compose.sh pair|stack|single OUT.jpg IMG [IMG]` makes 1600x2000 (4:5) cards. Guides list 4:5 as the tallest safe size, but X publishes no rule for it. Check post 1's preview in the composer before posting; if it crops, re-cut the cards at 16:9. `pair` puts two phone panels side by side and `stack` stacks two Mac or iPad panels. The script refuses a card over 5 MB.
- An App Preview or keynote video (`keynote-video` skill) may replace post 1's card when it is current for this version. An older video shows UI the release changed, so don't use one.
- Look at every card at phone size before handing the folder over.

## Deliver
- It posts itself from arch with `unrager post` (his browser session, free): `~/claudeconfig/scripts/announce-when-live schedule <app-id> <version> <thread.md> <YYYY-MM-DD>` on arch arms a timer for 16:00 UTC that day, which waits until the US store shows the version, posts only between 13:00 and 20:00 UTC and disables itself. Check the thread first with `unrager post --dry-run <thread.md>`; `announce-when-live status` lists what is armed. The thread file uses unrager's format: a `## N` heading per post, its text, `Media:` and one `Alt:` line per image.
- Arm it only once he has approved the thread text; a public post goes out on his word.
- Time it for his audience, which is mostly US developers: 16:00 UTC, only once the store page shows the new version. He should answer replies for the first two hours.
- A test post is deleted through unrager-serve on arch: `curl -X DELETE http://127.0.0.1:7777/api/tweets/<id>`.

## Commit
Commit the folder to the app's repo in its own commit ("Add the <App> <version> announcement thread"). Do this before posting day, so the text is reviewed against the build that ships.
