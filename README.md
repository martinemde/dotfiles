# Dotfiles

Personal dotfiles for macOS, Linux, and containers, managed with [chezmoi](https://www.chezmoi.io/).

## Install

With chezmoi installed:

```sh
chezmoi init --apply martinemde
```

Otherwise, clone this repo and run `./install.sh`.
See [installation](docs/installation.md) for prerequisites and options.

On macOS, choose `work` at the “Which host” prompt for the smaller Brewfile.
On an existing Mac, use `chezmoi edit-config` to set `hosttype = "work"` under
`[data]`. Preview the selected list with `chezmoi cat ~/.Brewfile`, then run
`chezmoi apply`. Edit `home/.chezmoitemplates/Brewfile.work` to change the work
list. The `home` profile keeps the full Brewfile and Mac App Store bundle.

## Make changes

Edit source files in `home/`, not the installed copies in `~/`.

```sh
chezmoi diff
chezmoi apply
```

## SSH

`~/.ssh/config` is machine-local. Chezmoi manages shared settings in
`~/.ssh/config.d/90-dotfiles.conf` and adds `Include config.d/*.conf` to the main
config on apply if missing. Local settings come first and take precedence.
Existing main-config content is kept, including settings from before this migration.

## Zellij

The status bar uses the same Nerd Font OS icons as Starship, including Raspberry Pi OS.
On narrow terminals, tabs take priority: branch/clock hide first, then OS/mode/session.
The clock shows hours and minutes. zjstatus hides whole sections, not individual tab
names; many tabs or a very long tab name can still exceed the screen width.

Layout changes take effect in new sessions or tabs; existing status bars keep their
loaded configuration.

## Herdr

Chezmoi tracks `~/.config/herdr-app/settings.json`, `keys.json`, the custom
Catppuccin Espresso theme, and the Zellij-style key mod. Session state, window
positions, generated files, and bundled mods stay machine-local.

Run `chezmoi update` on another computer to pull and apply these settings.
The configured MonoLisa fonts must already be installed there.

## Dvorak colon (macOS)

Chezmoi installs **Dvorak colon** in `~/Library/Keyboard Layouts/`. It is Apple's
Dvorak layout with only `:` and `;` swapped, including Caps Lock, Command, and
Control variants. Option characters and dead-key accents are unchanged.

After `chezmoi init --apply martinemde` (or `chezmoi update` on an existing Mac),
add **Dvorak colon** in System Settings → Keyboard → Text Input → Edit.
Log out and back in if it does not appear. Selecting the input source stays
machine-local; Linux and containers do not install the bundle.

## Workflow security

Audit active workflows in accessible `martinemde/` repositories with Bun and your
existing `gh` authentication:

```sh
bin/check-workflow-security-coverage --json
```

Exit 0 means recognized configuration, 1 means confirmed gaps, and 2 means evidence
needs review or could not be read. The command never changes repository settings.
See [scope and limits](docs/workflow-security.md).

## Reference

- [Tool and setup notes](docs/)
- [Download security](docs/download-security.md) and [updates](docs/renovate.md)
- [Tests](docs/testing.md)
- [Agent instructions](AGENTS.md)

## License

[ISC](LICENSE) — Ivy Evans, Martin Emde.
