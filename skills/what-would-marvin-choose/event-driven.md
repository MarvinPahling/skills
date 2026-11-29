# Event-driven designs

When services talk mostly through events, connect them with a message broker, normally NATS. Define every message in protobuf and generate the types for each service from the `.proto` files. Reason: the shared schema gives type safety from producer to consumer, and the broker keeps services loosely coupled, because no service calls another one directly.

## Code generation

Generate the code for every language with the Buf CLI (`buf generate`) from one `buf.gen.yaml`:

| Language | Library | Reason |
| --- | --- | --- |
| Python | [protobuf-py](https://protobufpy.com/) (`protobuf-py`, with `protoc-gen-py` and `buf-bin` as dev dependencies) | Readable, typed classes that pass the full conformance suite, with no third-party dependencies. |
| TypeScript | [Protobuf-ES](https://github.com/bufbuild/protobuf-es) (`@bufbuild/protobuf`, `@bufbuild/protoc-gen-es`) | Passes the full conformance suite, and comes from Buf like protobuf-py. |
| Rust | [buffa](https://github.com/anthropics/buffa) (`buffa`, buf plugin `buf.build/anthropics/buffa`) | Passes the full conformance suite, supports editions, and runs through `buf generate` like the other two. |

## Documentation

The same `buf generate` run writes the schema docs in HTML and Markdown with [protoc-gen-doc](https://github.com/pseudomuto/protoc-gen-doc), the buf remote plugin `buf.build/community/pseudomuto-doc`. Reason: the docs come from the comments in the `.proto` files, so they change with the schema. Add the plugin once per format:

```yaml
plugins:
  - remote: buf.build/community/pseudomuto-doc
    out: docs
    opt: html,index.html
  - remote: buf.build/community/pseudomuto-doc
    out: docs
    opt: markdown,README.md
```

protoc-gen-doc reads proto2 and proto3 files. It does not read protobuf editions files, so write the schema in proto3 syntax.

## Layout

The `.proto` files live in `proto/`. `buf.yaml` (with `modules: [{path: proto}]`) and `buf.gen.yaml` sit at the repo root.

When two or more services share a schema, put the generated types and the RPC code in shared libraries under `lib/`, with one subdirectory per language. Each service depends on the library for its language and does not keep its own copy of the generated code. Reason: every service imports the same types from one place, so a schema change updates all of them.

```text
buf.yaml
buf.gen.yaml
proto/      # .proto files
docs/       # generated HTML and Markdown docs
lib/
  python/   # Python package with the protobuf-py code
  ts/       # TypeScript package with the Protobuf-ES code
  rust/     # Rust crate with the buffa code
```
