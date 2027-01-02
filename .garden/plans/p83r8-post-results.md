# Promote a result to a post

What Joe asked for on 2027-01-01: the site is hosted on garden.joebad.com; an action promotes a result to a post; a preview stage is where its contents are reviewed for IP addresses and sensitive information; an agent can be asked to review the preview; then it is published to the main site. The site is rendered on the server, and a refresh gives the latest posts by people.

## Chosen unless Joe says otherwise

- The timeline is at garden.joebad.com/posts, so that the front page and docs stay where they are.
- Anybody can read published posts. Only people on a list may publish, and at first that is Joe.
- An agent's review is advice. A person publishes, unless they allow the agent to do it for that post.
- Posts, pictures and videos are kept on a lasting volume with a backup, not in the site's image.

## To know

- garden.joebad.com is the Fly app `garden-joebad`, whose code is in `site/` of joe307bad/garden and which serves plain files today. Its pages forbid nearly everything by their content security policy, so video and pictures need a look.
- Garden's own code is still in blood, on the PR stack. The server part that holds posts goes there, and a small change in joe307bad/garden sends /posts to it.
- Text in pictures can be read on the Mac with Apple's Vision, without sending them anywhere.
- It is tested on this Mac, with a server of its own. Deploying, and anything that costs money on Fly, waits for Joe's yes.

## How it works

- `garden posts serve` is a server of its own, apart from the team's server, and keeps everything in one folder. `garden posts allow NAME` on it gives somebody a line to sign in with; it works once. `garden posts people` and `remove` show the list and take somebody off it.
- A device gets two keys: one for its person, one for the agents on it. With the agents' key nobody can say that a mark is fine, take a post down, or publish a post that no person allowed for it. Any change takes that permission back.
- A preview goes to the site at once and only its people can open it, in the app or in a browser through a link that works once. It isn't in the timeline and search engines are told to stay away.
- Garden reads the texts, and on the Mac and the iPhone also what stands in each screenshot and in two pictures per second of each recording, all on the device itself. It marks IP addresses, host names, e-mail addresses, home folders, and tokens and keys.
- A post can be published once every mark is decided and somebody has looked through it as it is now. Each change needs a new look.
- What is published is a clean copy: a picture is made anew without the part that was covered, and a video loses its notes on where and with what it was made.

## What it can't promise

- It doesn't recognise people's names, postal addresses or anything else that only a reader would see is private. Somebody has to look, and an agent can help.
- Something that shows for less than half a second in a recording may not be read. A part of a video can't be covered: the whole video is left out.
- Sound isn't gone through. A video with sound is marked, and a person says whether it is fine.
- An agent on a device runs as that device's person, so one that set out to could read the person's key from Garden's files. The two keys stop mistakes, not an agent that means harm.
- A device without ffmpeg can't turn an older recording into one that every browser plays, and says so and leaves it out.
