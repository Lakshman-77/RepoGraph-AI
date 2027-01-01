# Release checklist

## Before publishing

- Review the [MIT license](../LICENSE), attribution, [third-party components](../NOTICE.md), version and [changelog](../CHANGELOG.md).
- Check `git status --short --ignored`. Exclude local credentials, downloaded repositories, caches, database volumes, environments and generated reports. Review commit identity and the staged diff before sharing.
- From a clean checkout follow [the deployment guide](deployment.md). Run the unit tests and the frontend production build. Run the demo smoke test and verify a pinned link in a browser.
- Use [the demo script](demo.md) and check that the evaluation page still identifies the dataset and limitations. Run the [answer benchmark](../evaluation/QUALITY.md) after changing explanations or framework analysis and inspect failures. Review benchmark artifacts if retrieval changed.
- Set up a private reporting contact or GitHub private vulnerability reporting before inviting external contributors.

## Screenshot and demo checks

- Capture the [walkthrough](demo.md) with a clean browser session using the pinned sample. Use a 1440 × 960 viewport for desktop and 390 × 844 for mobile. Include the source excerpt in the assistant capture. Check that no personal repositories, browser profiles or credentials are visible.
- Keep the [README screenshots](screenshots/) in sync with the interface. Confirm the graph and impact report refer to Serializer.loads, and that evaluation displays the six-repository review.
- Run `python3 scripts/smoke.py --demo` after changing the demo. The check verifies the source, citation range and the presence of a caller for the selected method. Use `--chat` with the chat profile to require a generated overview.

## GitHub release

Use a repository controlled by the maintainer. Confirm the owner, repository visibility and license before pushing. Review GitHub Actions results on the proposed release commit. Create a version tag only on a verified commit. Attach the source archive and checksum to the release with a short summary of the supported Python, JavaScript and TypeScript scope. The workflows do not publish a package or deploy a public service.

## Rebuild a source archive from a reviewed commit

```sh
version=$(git show HEAD:repograph/__init__.py | awk -F'"' '/^__version__ = / {print $2}')
test -n "$version" || exit 1
name="repograph-ai-$version"
git archive --format=zip --prefix="$name/" -o "../$name.zip" HEAD &&
  (cd .. && shasum -a 256 "$name.zip" > "$name.zip.sha256" && shasum -a 256 -c "$name.zip.sha256")
```

Inspect the archive contents before sharing. A Git source archive contains tracked files only and does not carry over Git metadata.
