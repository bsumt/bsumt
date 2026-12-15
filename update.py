"""Rebuild the pull request list in README.md.

Lists every public PR by USER in repos USER doesn't own, keeping merged and
open ones (closed-unmerged PRs are left out). Repos are sorted by stars.
Runs daily from .github/workflows/update.yml; set GITHUB_TOKEN to avoid
the low unauthenticated rate limit.
"""

import json
import os
import re
import time
import urllib.parse
import urllib.request

USER = "bsumt"
README = "README.md"


def get(path, params):
    url = "https://api.github.com/" + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req) as resp:
        return json.load(resp)


def my_prs():
    prs, page = [], 1
    while True:
        data = get("search/issues", {
            "q": f"is:pr author:{USER} is:public",
            "per_page": 100,
            "page": page,
        })
        prs += data["items"]
        if len(data["items"]) < 100:
            return prs
        page += 1
        time.sleep(2)


def stars(full_name):
    # Search endpoint, so this also works where repos/{owner}/{repo} is blocked.
    data = get("search/repositories", {"q": f"repo:{full_name}"})
    return data["items"][0]["stargazers_count"] if data["items"] else 0


def main():
    repos = {}
    for pr in my_prs():
        full_name = pr["repository_url"].split("/repos/", 1)[1]
        if full_name.split("/")[0].lower() == USER.lower():
            continue  # skip my own repos
        merged = pr["pull_request"].get("merged_at") is not None
        if pr["state"] == "open" or merged:
            repos.setdefault(full_name, []).append((pr, merged))

    rows = []
    for full_name, prs in repos.items():
        prs.sort(key=lambda p: p[0]["created_at"], reverse=True)
        rows.append((stars(full_name), full_name, prs))
        time.sleep(2)
    rows.sort(key=lambda r: r[0], reverse=True)

    out = "\n"
    for count, full_name, prs in rows:
        name = full_name.split("/")[1]
        out += f"#### [{name}](https://github.com/{full_name}) ![](./assets/star.svg) {count:,}\n"
        for pr, merged in prs:
            icon = "merged" if merged else "open"
            title = pr["title"].replace("[", "\\[").replace("]", "\\]")
            out += f"- [{title}]({pr['html_url']}) ![{icon}](./assets/{icon}.svg)\n"

    with open(README) as f:
        readme = f.read()
    readme = re.sub(
        r"<!--PRS BEGIN-->.*<!--PRS END-->",
        lambda _: "<!--PRS BEGIN-->" + out + "<!--PRS END-->",
        readme,
        flags=re.DOTALL,
    )
    with open(README, "w") as f:
        f.write(readme)


if __name__ == "__main__":
    main()
