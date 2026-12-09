"""Scaffold a new motion graphic project: motion/<slug>/ in the repo.

    python3 new_project.py SLUG "Working title"

Creates (and refuses to overwrite an existing project):
  motion/<slug>/
    README.md                 how to rebuild, filled in as you go
    onscreen-copy.md          every line on screen (ship-gated)
    narration-script.md       the narration and, later, which take was used where
    linkedin-post.md          the post copy (ship-gated)
    storyboard/               storyboard page (HTML) and its generator
    blender/build.py          scene template: stat hook, compass, end card
    audio/build_audio.py      score + sfx template, timed to the template
    audio/audio_kit.py        synth kit (copied so the project rebuilds the same forever)
    audio/mix_voice.py        voice cut, clean, place, duck, master (copied, same reason)
    audio/source/             the voiceover recording(s) go here
    fonts/                    Outfit, Doto, JetBrains Mono (OFL)
    export/                   final MP4 and thumbnail
"""
import os
import re
import shutil
import subprocess
import sys

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    slug, title = sys.argv[1], sys.argv[2]
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
        sys.exit("slug: lowercase words joined by hyphens, like nil-other-98")
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip() or os.getcwd()
    P = os.path.join(root, "motion", slug)
    if os.path.exists(P):
        sys.exit(f"{P} already exists. Pick another slug or edit that project.")
    for d in ("storyboard", "blender", "audio/source", "export"):
        os.makedirs(os.path.join(P, d))
    open(os.path.join(P, "audio/source/.gitkeep"), "w").close()
    open(os.path.join(P, "export/.gitkeep"), "w").close()
    shutil.copytree(os.path.join(SKILL, "assets/fonts"), os.path.join(P, "fonts"))
    shutil.copy(os.path.join(SKILL, "templates/build.py"), os.path.join(P, "blender/build.py"))
    shutil.copy(os.path.join(SKILL, "templates/build_audio.py"), os.path.join(P, "audio/build_audio.py"))
    shutil.copy(os.path.join(SKILL, "scripts/audio_kit.py"), os.path.join(P, "audio/audio_kit.py"))
    shutil.copy(os.path.join(SKILL, "scripts/mix_voice.py"), os.path.join(P, "audio/mix_voice.py"))
    for name in ("README.md", "onscreen-copy.md", "narration-script.md", "linkedin-post.md"):
        s = open(os.path.join(SKILL, "templates/project", name)).read()
        open(os.path.join(P, name), "w").write(s.replace("{{TITLE}}", title).replace("{{SLUG}}", slug))
    print("created", os.path.relpath(P, root))
    for dp, _, fs in sorted(os.walk(P)):
        for f in sorted(fs):
            if not dp.endswith("fonts"):
                print("  ", os.path.relpath(os.path.join(dp, f), P))


if __name__ == "__main__":
    main()
