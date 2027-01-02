# Putting results and releases online

https://garden.joebad.com is files that Fly serves. Results and releases need three things more: a place where people sign in, a
disk for the posts, and a deploy. Nothing of this happens by itself: no workflow deploys, and until `POSTS_LOGIN` is filled in,
`sh site/deploy.sh` publishes the site as it always was, without a link to results, a disk or a dollar more.

## What it costs

| | a month |
| --- | --- |
| The machine with 512 MB instead of 256 MB, as a screenshot is taken apart when somebody posts it | about 3.69 instead of 2.19 dollars |
| A volume of 1 GB for the posts, their pictures and videos | 0.15 dollars |
| A snapshot of it every day, kept for 30 days: 10 GB of them are free | nothing |
| Keycloak on a machine of its own with 2 GB, if it isn't on the internet already | about 13 dollars |

The prices are those of docs.fly.io/about/pricing on 1 January 2027. The machine for Keycloak can be any that has an https address.

## Once, before the first deploy

1. People and readers need to reach Keycloak, with the realm `garden`, at an https address, such as
   https://login.example.com/realms/garden. The one that a team's server uses does, if browsers anywhere can open it. Nobody can
   make an account there by themselves: whoever looks after it adds people.
2. Tell Keycloak about the site:

       garden posts client --address https://garden.joebad.com > site.json

   In its admin pages, choose the realm `garden`, then Clients, then Import client, and that file. It holds no secret.
3. In `site/fly/results/fly.toml`, write the realm's address at `POSTS_LOGIN`.
4. Try it here, with a Keycloak of its own, where `joe` and `ann` sign in with their name as password:

       sh site/try.sh              # http://127.0.0.1:8080
       sh site/try.sh done

5. Make the disk. Fly makes it by itself at the first deploy too:

       fly volumes create posts --app garden-joebad --region iad --size 1 --snapshot-retention 30

## Each time

    sh site/deploy.sh

It builds the site, and Garden for Linux for its posts server, and publishes both. The posts are on the disk, and stay. While the
machine changes over, the site is away for some seconds, as one disk belongs to one machine.

## Looking after it

    fly ssh console --app garden-joebad -C "posts people"            # who signed in, and where
    fly ssh console --app garden-joebad -C "posts stop NAME"         # can't read or publish there any more; their posts stay
    fly ssh console --app garden-joebad -C "posts resume NAME"
    fly ssh console --app garden-joebad -C "posts down ID"           # takes anybody's post down

Somebody whose account is taken away in Keycloak is out within 5 seconds. Everybody who can sign in can publish.

To bring posts back from a snapshot: `fly volumes snapshots list VOLUME`, then
`fly volumes create posts --app garden-joebad --snapshot-id ID`, and deploy again.

To go back to a site without results, empty `POSTS_LOGIN` again and deploy. The disk keeps the posts until
`fly volumes destroy`.
