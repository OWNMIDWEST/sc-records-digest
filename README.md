# SC records digest

The website and Friday update for the SC records digest. **No county records are in this repository.** They sit in Supabase and open only for people the owner has added.

## Launch (once)

1. **Make your login.** In Supabase, open the *SC Records Digest* project, then Authentication, Users, Add user, Create new user. Use the owner email, choose your own password and leave *Auto Confirm User* ticked.
2. **Upload these files.** On GitHub, create a public repository named `sc-records-digest`. Choose *uploading an existing file* and drag in everything from this folder, including `.github`.
3. **Turn on the site.** In the repository: Settings, Pages, Deploy from a branch, `main`, `/ (root)`, Save. The address is `https://YOUR-GITHUB-NAME.github.io/sc-records-digest/`.
4. **Turn on the Friday update.** In Supabase: Settings, API Keys, copy the *secret* key. In GitHub: Settings, Secrets and variables, Actions, New repository secret, named `SUPABASE_SECRET_KEY`. Never put that key anywhere else.
5. **Test the update.** In GitHub: Actions, *Friday digest*, Run workflow.

## Day to day

- **Add or remove people:** the *Who can sign in* section, which only the owner sees.
- **Run status:** the *Run status* page shows which counties ran, failed or didn't run on the latest Friday. If any part fails, the GitHub run is marked failed too.
- **Run a county again:** on the *Activity* page, tick the county and press *Run ticked counties*. This needs a GitHub key saved in Supabase (Edge Functions, Secrets) as `GITHUB_RUN_TOKEN`: a fine-grained token for this repository only, with *Actions: Read and write*. If a deed county misses a week, its next good run also goes back for what it missed, up to 35 days.
- **Activity:** the *Activity* page, owner only, lists sign-ins, searches, copies and changes.
- **Backup:** *Download backup* saves everything as one JSON file. Each Friday run also saves a copy in Supabase, Storage, `backups`.
- **Friday update:** about 5:07pm Eastern; GitHub can start it late. It covers Greenville and Anderson probate, and Pickens and Spartanburg deeds. The run's log shows counts only, never names.
- GitHub pauses scheduled runs in a public repository after 60 days with no changes to it. If that happens, press *Enable workflow* in Actions.
