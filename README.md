# Steam Price Archive

> ## ⚠️ This whole project is vibe coded
> I would rather it wasn't. But I'm not a programmer, I'm a complete beginner, and I wanted to fix this problem, so I did what I could: I used AI. **An AI (Claude) wrote all of the code and this page.** The ideas and decisions are mine.
>
> Expect mistakes, and please read the code before you rely on it.
>
> **If you're a real developer, please make this better.** Fix it, rewrite it, or build your own version from it. I'd be happy to see that.

A small bot that saves the price of everything on Steam once a day. For now it saves the prices of the Saudi Arabia store (SA). Other countries can be added.

## Why I made it
I wanted to see past Steam prices in my own currency on my Steam Deck. The open data I found covered many games, but I couldn't find DLC in it. So I tried to fill the gap myself.

This is not made by Valve, SteamDB or Open-SteamDB. Prices come straight from Steam. Nothing is taken from SteamDB.

## What it saves
Games, DLC, demos, software, soundtracks, videos and hardware, plus the packages and bundles sold on their pages. Prices are saved only when they change.

## How to read it
Prices are in `data/<country>/<kind>/<file>.json`. The kind is `app`, `sub` (packages) or `bundle`.
The file is the ID without its last digit, then the last three digits of that. Elden Ring is app 1245620, so it is in `data/SA/app/562.json`:

```json
"1245620":{"name":"ELDEN RING","type":"game","prices":[[1798480000,16185,24900,35,1799085600]]}
```

Each price is `[time, price, full price, discount %, sale end]`.
- Times are Unix seconds (UTC).
- Prices are in hundredths: `16185` is 161.85.
- `0` means free. `null` means it is not sold in that country.
- The sale end is there only during a sale, and only if Steam gives one.

`data/status.json` says when the last full check was.

## Good to know
- History starts on the day the bot first ran. Older prices cannot be recovered.
- The first time in an item's list is when the bot first saw that price. The price may be older.
- The bot looks once a day, so a very short sale can be missed.
- An app's normal package has the same price as the app, so it is not saved twice.
- It uses Steam store addresses that Valve does not document. They can change.

## Open source: use it, change it, help
All of it is open source under the [MIT License](LICENSE). You don't need to ask me first. You can use it, copy it, change it and share it, even in your own projects.

Ways to help, big or small:
- **Found a mistake or have an idea?** Open an issue. Simple words are fine, I'm learning too.
- **Can code?** Send a pull request. Rewriting the AI's code properly is very welcome, even all of it.
- **Want to take it further?** Fork it and make your own version.
- **Live in another country?** Run your own copy for your prices (see "Run your own" below).
- **Making an app, website or plugin?** Use the data in it.

## Did the AI use your code?
AI learns from other people's code, and I can't always tell where something came from. If the AI used your code here and you don't like it, **just message me (open an issue) and I will take the project down or archive it.**

I vibe code a lot, but I'm trying to learn. I only post things that fix an inconvenience I had myself.

## Who made this
- **Code: 100% Claude**, an AI made by Anthropic. Claude also wrote this page.
- **Me:** the idea and the decisions.

GitHub shows my account on the files because they were uploaded from it.

## Open-SteamDB
[Open-SteamDB](https://github.com/LOVAHE/Open-SteamDB) inspired this. `export_osdb.py` copies this archive into its file layout.

## Run your own
1. Copy these files into a public GitHub repository.
2. Open **Actions**, choose **Save Steam prices**, then **Run workflow**.

It then runs by itself every day. For other countries, add a repository variable named `COUNTRIES`, for example `SA,US`. Each country takes about 330 requests a day.

The code is under the MIT License. I claim no rights over the price data: it is a record of Steam's public prices, so use it freely.
