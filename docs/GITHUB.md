# GitHub Sync Notes

A local git repository is created in this folder.

Recommended secure authentication:

```bash
gh auth login
# then:
gh repo create segam-osd-profiler --private --source . --push
```

Alternative SSH flow:

```bash
git remote add origin git@github.com:<your-github-user>/segam-osd-profiler.git
git push -u origin main
```

Do not store personal access tokens inside this repo or in chat transcripts.
If a token was pasted into chat, revoke it in GitHub and generate a new one only when needed.
