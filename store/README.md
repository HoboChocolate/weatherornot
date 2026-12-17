# Store assets

Drawn, not exported from a design tool, for the same reason everything
else here is: `assets.py` uses the app's own palette from
`desktop/ui/theme.py` and the same clock-and-snowflake geometry as the
launcher icon in `android/app/src/main/res/drawable/`, so the listing and
the app cannot drift apart.

```
python3 store/assets.py
```

| File | Size | Where it goes |
|------|------|---------------|
| `play-icon-512.png` | 512x512 | Play Console app icon. Square and unrounded; Play applies its own mask. |
| `play-feature-1024x500.png` | 1024x500 | The banner at the top of the store page. No transparency, as Play requires. |

**Screenshots are not here on purpose.** Play wants screenshots of the
Android app on a real screen, and rendering the browser build at phone
size would be a picture of a different program. They come off a device.

The listing copy, the Data safety answers, the exact-alarm declaration
and the content rating answers live in a separate document rather than in
the repository, because they are filled into a web form once rather than
built.

## Privacy policy

Play requires a hosted URL: <https://hobochocolate.com/weatherornot-privacy>,
whose source is in the `hobochocolate_com` repository. If the app ever
gains analytics, a crash reporter or an ad SDK, that page and the Data
safety answers both have to change in the same week.
