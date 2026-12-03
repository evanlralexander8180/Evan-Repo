# Sound library research (Dec 3, 2026)

Star counts pulled from the GitHub API on 2026-12-03.

## Bottom line

- Pick: **Epidemic Sound official MCP connector** (hosted, closed source, so no GitHub stars).
- Already have: Epidemic Sound **sound effects** through the Higgsfield connector (`search_sound_effects` returns `epidemic_sound:` IDs). Music is the gap.
- Repos are the wrong place to shop for a brand's music. The good open-source options are AI generators or Creative Commons scrapers, and both carry licensing risk for public content.

## How to connect Epidemic Sound

1. Go to https://claude.ai/customize/connectors
2. Browse the directory, find Epidemic Sound, click Connect, sign in with your Epidemic account.
3. If it is not listed: Add custom connector with URL `https://www.epidemicsound.com/a/mcp-service/mcp`. The custom route also gets the voiceover tools, which the directory version leaves out.
4. Start a new session so the tools load.

Search and preview are free. Downloads need a paid Epidemic Sound plan. The connector uses your existing Epidemic license, not a new one. The MCP server is labeled beta.

## Options compared

| Option | Stars | What it is | Cost / license | Verdict |
|---|---|---|---|---|
| Epidemic Sound MCP (official) | n/a | 55k tracks, 250k SFX, recuts, loops, stems | Search free, downloads need paid plan | **Use** |
| facebookresearch/audiocraft | 23,991 | MusicGen / AudioGen models | Code MIT, weights non-commercial, needs GPU | Skip |
| Leonxlnx/earshot | 6,320 | CPU sound-effect synth, MCP + Claude Code plugin | MIT, rendered audio free to use | Watch. Created Oct 2026, star count unverified |
| Stability-AI/stable-audio-tools | 3,922 | Stable Audio training/inference | Stability license, needs GPU | Skip |
| elevenlabs/elevenlabs-mcp | 1,561 | Voice, SFX, music via API | API key, free tier. Archived Aug 2026, moved to hosted MCP | Runner-up for voiceover |
| kapishdima/soundcn | 975 | 700 UI sounds for React sites | Mostly CC0, WoW set non-commercial | Only if a site needs UI sounds |
| kanaworksai-hue/audio-studio-mcp | 728 | Local songs, BGM, SFX | Needs 16 GB Mac or NVIDIA GPU, model terms apply | Skip |
| MTG/freesound | 391 | Source of freesound.org | AGPL | Context only |
| HamSanders/soundbox | 285 | Open alternative to ElevenLabs/Suno | Open weights, local GPU | Skip |
| MTG/freesound-python | 160 | Freesound API client | MIT | Skip |
| sonilo-ai/skills | 117 | Skills for Sonilo licensed music API | Paid API | Watch |
| johnkimdw/freesound-mcp-server | 12 | Freesound search MCP | Free key, per-clip CC licenses | Skip |
| Losera/soundfetch | 5 | License-aware Openverse/Freesound/Archive MCP | Beta, per-clip licenses | Skip |

## Risks

- Freesound and Openverse clips carry per-clip licenses. CC-BY needs attribution, NC bans commercial use.
- AI-generated music terms vary by model. Human-made licensed music is the safer default for brand content.
- New repos with fast star growth may be inflated. Treat stars as a weak signal.
