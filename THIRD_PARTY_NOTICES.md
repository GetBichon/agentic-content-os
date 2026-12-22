# Third-party notices

The [MIT License](./LICENSE) covers this project's original work. The integrations below use separately installed software or external services. Their terms continue to apply if you use them or package them with your own distribution.

## Lemo-Opuscar

The [animation adapter](./tools/opuscar.py) downloads [Lemo-Opuscar by Lemomo (LemoLab)](https://github.com/lemomo-ai/lemo-opuscar) into a separate local directory when you run the install command. The [license for the pinned revision](https://github.com/lemomo-ai/lemo-opuscar/blob/439b98af08b04400f8fd8a8dd19cd773c0c96532/LICENSE) distinguishes several uses.

- **Code** — The upstream project's own code is MIT-licensed. Retain its copyright and permission notices when distributing copies or substantial portions.
- **Skill and style guides** — Upstream Markdown files and designated image prompts use [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). When sharing under that license, credit the creator, link to the license, identify changes, and keep the use noncommercial.
- **Making films** — Additional permission covers using and adapting the guides to make films, including commercial and client work, and delivering the relevant project files to the client. Commercial use of the guides outside that permission, including incorporation into a commercial skill or service, requires a separate license.
- **Demo media** — [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) covers the project's licensable contributions to demo films and images. Check each demo's credits and the upstream exclusions for voices, music, characters, and other third-party assets before reuse.

## Other integrations

| Workflow | Tool or service | Applicable terms |
| --- | --- | --- |
| [Audio timing](./workflows/audio.md) | [librosa 1.0.1](https://pypi.org/project/librosa/1.0.1/) | ISC |
| Audio and video processing | [FFmpeg and ffprobe](https://ffmpeg.org/legal.html) | LGPL or GPL depending on the build. Check build options before redistribution. |
| Narration and alignment | [ElevenLabs](https://elevenlabs.io/terms-of-use) | Check the account plan and voice permissions before commercial use. |
| Optional video editing | [Remotion](https://www.remotion.dev/pricing) | Check the license for your team and use case. |
| Traditional Chinese checks | [opencc-python-reimplemented](https://pypi.org/project/opencc-python-reimplemented/) | Apache 2.0 |
| [Carousel rendering](./tools/render_carousel.py) | [Chrome](https://www.google.com/chrome/terms/) or [Chromium](https://chromium.googlesource.com/chromium/src/+/main/LICENSE) | The selected browser's terms apply. |
| [Blog covers](./workflows/07-blog.md) | [Pillow](https://pypi.org/project/pillow/) | MIT-CMU |
| Blog analytics | [Google Search Console API](https://developers.google.com/terms), [google-auth-oauthlib](https://pypi.org/project/google-auth-oauthlib/), [Requests](https://pypi.org/project/requests/), [keyring](https://pypi.org/project/keyring/) | Google API terms apply to the service. google-auth-oauthlib and Requests use Apache 2.0. Keyring uses MIT. |
