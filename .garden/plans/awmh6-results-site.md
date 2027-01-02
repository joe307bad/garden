# A static site with a timeline of results and releases

`garden site` makes it, in a folder that somebody names. Garden uploads nothing and publishes nothing by itself. How to use it is in `site/docs/garden/results-site.mdx`.

## How it is done

- `garden/core/site.blood`: an entry, and the pages made from it. Pure, so it can't read or send anything.
- `garden/cli/site.blood`: drafts, publishing, correcting and taking down.
- `draft` shows everything that would be public, in words and as a page, and ends with a code made from all of it. `publish CODE` puts out exactly that; a draft that changed since is refused.
- What becomes public is a list of its own (`Entry`), so nothing that is added to a ticket or a result later gets out unnoticed. The machine, the agent, the branch, the goal, the plan and why a test failed aren't in it.
- Pages have no script, and no address but links that somebody wrote.

## Chosen, as Joe hasn't said

- **One site or more:** each folder is a site of its own, and can hold several applications.
- **How a release gets there:** by hand, with its version, notes and downloads. `tools/release.sh` is as it was.
- **Who publishes:** whoever types the command. There is no button in the apps and no tool for agents, so that nothing gets out because an agent thought it should.
- **Videos** become H.264 at 15 frames a second, as `mrfx9-media-storage` found good enough, if ffmpeg is there.

## Open, for Joe

- Where it is hosted, and at which address.
- Whether everybody may see it.
- Whether the apps should have a button for it.

## Tests

`.garden/tests/site.robot`: a shop whose tests really ran, the site in Chrome from 320 to 1440 points wide, and in Safari on a simulated iPhone. The recording in it is made by ffmpeg, as no window opens in that run.
