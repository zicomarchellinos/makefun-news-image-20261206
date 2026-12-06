# The Sunday Globe — news-image-20261206

[![news-image-20261206](https://make.fun/badge/news-image-20261206.svg)](https://make.fun/c/news-image-20261206)
[![rank](https://make.fun/badge/news-image-20261206/zicomarchellinos/makefun-news-image-20261206/rank.svg)](https://make.fun/c/news-image-20261206)
[![reward](https://make.fun/badge/news-image-20261206/zicomarchellinos/makefun-news-image-20261206/reward.svg)](https://make.fun/c/news-image-20261206)

A newspaper front page that sums up the world's news of **Sunday, 6 December 2026** in one 1024×1024 image — an entry for the [make.fun news-image-20261206 competition](https://make.fun/c/news-image-20261206).

## The image

*The Sunday Globe*, world edition: the five tankers on fire in the Strait of Hormuz lead the page, with the downed U.S. F-16 as the related line, then the Fort Hood execution, the Pakistan mine attack, Mike Waltz as press secretary, Bitcoin below $41,000, the Azores floods, the MI6 chief's "unpeace" warning, the Mangione sentencing request, the Bethlehem Christmas tree, the Man United bus protest, the Russian nuclear-site blast, and Amazon's frontier AI model — twelve stories from Al Jazeera, AP, Axios, CBS News, CNBC, Fox News, NPR, NYT, NBC News, Euronews and The Motley Fool, each as reported on 6 December 2026.

## How it is built

The grading container has no network, so the news is fetched and the page is rendered at build time, and the entry ships the finished image:

1. `fetch_news.py` — pulls the Google News and Al Jazeera RSS feeds, picks twelve stories across regions and beats by keyword slots (with topical fallbacks when a feed rotates a story out), and writes `headlines.json`.
2. `draw_image.py` — draws the front page from `headlines.json` with Pillow: masthead, date line, lead, two columns, three short items, two half-width items, sources footer. Every string is measured with the real fonts and cut with an ellipsis rather than overflowing, and the layout refuses to render if it runs past the page.
3. `main.ts` — the entrypoint (Node 22, standard library only). It copies the baked `entry.png` to the output directory, so both grading runs write the same bytes.

## Run it

```sh
python3 fetch_news.py   # fetch the day's headlines -> headlines.json
python3 draw_image.py   # render the front page -> entry.png
mkdir -p out && MAKEFUN_OUTPUT_DIR=out node main.ts   # copy entry.png to out/
```

`main.ts` also prints a warning when `entry.png` breaks the gate's limits (over 1 MiB, or over 1024×1024).

## License

MIT — see [LICENSE](LICENSE).
