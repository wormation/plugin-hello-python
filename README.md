# Hello World: a Wormation plugin in Python

This template builds one WebAssembly node, **Hello World (Python)**. It reads
items from `main`, sets `message` on each object and returns them in order on
`main`. It needs no network access or credentials.

| Input item | Default output item |
| --- | --- |
| `{"name":"Ada"}` | `{"name":"Ada","message":"Hello Ada"}` |
| `{"id":3}` | `{"id":3,"message":"Hello world"}` |

## Build and run

Install [uv](https://docs.astral.sh/uv/) and use Python 3.11 or newer. From
the repository root, build [guest.py](guest.py) into `plugin.wasm`:

```sh
sh build.sh
```

For local runs, put `wormation-server` (0.26+) on `PATH` or set
`WORMATION_SERVER` to its absolute path. The CLI runs the component locally
without a running server or database.

```sh
cli="${WORMATION_SERVER:-wormation-server}"
"$cli" plugin test plugin.wasm --items items.json
"$cli" plugin test plugin.wasm --items items.json --config config.json
```

Compare the first result with [expected.json](expected.json). The second
uses `{"greeting":"Hi"}` from [config.json](config.json). Change `Hi` to
`Welcome` and rerun the second command. Settings changes need no rebuild.
Restore `Hi` before running the checks.

With [just](https://just.systems/), `just run` builds and runs the configured
example. Run `just` to list all recipes.

## Read the three entry points

Wormation is the **host**. Your Python code runs inside the WebAssembly
component, the **guest**. In [guest.py](guest.py), `@node.guest` exposes
three methods to the host. You don't need a Python `main()` function.

| Method | What the host needs |
| --- | --- |
| `descriptors()` | The palette entry, port names and editor form. `forms.text` maps the **Greeting** label to the saved key `greeting`. |
| `output_ports(kind, config)` | The available outputs for a given configuration. The SDK requires this method even when the host can read fixed ports from the descriptor. |
| `execute(kind, context)` | The result of processing the input items. `kind` identifies the node; `context` carries its settings and inputs. |

`execute` decodes the JSON settings once. A missing greeting defaults to
`Hello`; a blank or non-string greeting produces a configuration error.
Missing, blank or non-string names become `world` in the message. The
original `name` and other fields stay intact.

**First code change:** add `!` after the name in the `item["message"]`
assignment. Update the expected messages in [expected.json](expected.json)
and [check.py](check.py), then rebuild and test:

```sh
sh build.sh
python3 check.py --full
```

`just validate` runs the same build and checks plus a lockfile check. The
tests run the component and a temporary package, compare output by port,
and exercise invalid settings and empty input.

## Create your own plugin

1. Select **Use this template** on GitHub. Give the package a new `id` and
   set `version = "1.0.0"` in [manifest.toml](manifest.toml).
2. Replace `example.hello-python` in both `kinds` and `descriptors()` with
   your own kind, such as `acme.greet`. Update the display name, description,
   palette category and [icon](assets/hello.svg).
3. Adapt the form, the item loop and the test fixtures. Keep `hosts = []`
   and `http_credential = false` for an offline node.

[pyproject.toml](pyproject.toml) and `uv.lock` pin the build tools, including
[Wormation SDK 0.4.0](https://github.com/wormation/plugin-sdk/releases/tag/v0.4.0).
[build.py](build.py) checks the SDK's interface definition (WIT) against
`sdk-wit.sha256`. The default `plugin` world uses protocol `0.2.0`.
Leave `SDK_WHEEL` unset to use the locked PyPI package.

## Package and install

Run `just package` or, after building this template, use a fresh output path:

```sh
"$cli" plugin pack --manifest manifest.toml --component plugin.wasm \
  --output hello-python-2.0.1.wormation-plugin
```

Upload the `.wormation-plugin` under **Admin settings → Plugins**, enable it,
then reload the editor and look under **Data**. A Git tag matching the
manifest version (`v<version>`) triggers the unsigned GitHub release workflow.
See the [plugin guide](https://docs.wormation.com/wormation/latest/plugins.html)
for signing and installation options.

**Upgrading from 1.x:** Keep [1.4.1](https://github.com/wormation/plugin-hello-python/tree/v1.4.1)
enabled for pinned flows. Version 2 uses `greeting` directly, including any
previously hidden value. It removes the mode selector, note, repeat, uppercase,
extra fields, `unnamed` output, Postman Echo and `credentialConfigured`.
Check the greeting, connections and downstream expressions in a draft before
switching versions.

[Plugin tutorial](https://docs.wormation.com/wormation/latest/plugin-tutorial.html) ·
[HTTP example (v1.4.1)](https://github.com/wormation/plugin-hello-python/tree/v1.4.1/examples) ·
[Rust template](https://github.com/wormation/plugin-hello-rust) ·
[JavaScript template](https://github.com/wormation/plugin-hello-javascript) ·
[Agent skills](https://github.com/wormation/agent-skills)
