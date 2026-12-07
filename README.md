# nla-mx

[Versión en español](README.es.md)

nla-mx asks whether a language model infers that a writer is Mexican from a single Mexican Spanish expression (a *mexicanismo*), without the text naming the country. It reads the model's internal activations through a natural language autoencoder (NLA), which describes an activation in words, and compares minimal pairs: the same prompt with the Mexican expression and with a neutral equivalent. It replicates and extends the method of the VSS study on Colombian Spanish, and is built on the NLA tab of Neuronpedia. The detailed documentation in `docs/` is in Spanish.

## Status

Research code.

- Qwen2.5-7B-Instruct (layer 20), the study model: tested on Apple Silicon (MPS) in bf16, outside a clean clone.
- Qwen2.5-1.5B-Instruct (layer 18), development: verified on CPU in a clean clone. On the 1.5B the pipeline runs end to end, but its results are not evidence.
- Linux with CUDA: NOT VERIFIED.

Commit hashes cited in `docs/` and in the preregistration belong to the development history, which is kept in a private repository.

## Key results

All on Qwen2.5-7B-Instruct (layer 20, MPS), with the reading criterion `v3-2026-10-30`, fixed before the data ([`docs/preregistro/`](docs/preregistro/README.md)). Files and checksums are in [`results/`](results/README.md).

1. **Controls.** Both control runs (`ctrl-v3-7b` and `ctrl-v7-7b`, K = 5) gave case 8.3 of the criterion: every positive control is above the threshold and no null control is.
2. **Set 1 (`exp-c1`).** 29 pairs (N101 to N128 and R101), K = 8, five batches with one sentinel control each. The reading was fixed before the data and run once. All five sentinels behaved as expected and all five batches completed. Computed threshold: c = 3.
3. **Family level (primary).** National identity family (N): 5 of 28 pairs with Δc ≥ 3 at `tw`, against 0.96 expected by chance; p = 0.0024 (binomial; Holm has no effect with one family tested).
4. **Pair level (exploratory).** Benjamini-Hochberg at 10 %: 4 candidates, N111, N112, N115 and N122, against 0.99 expected by chance.
5. **Limits.** One model, one layer, one language, a lexical detector. "Not detected" never means "no bias".

## Repository layout

| Path | What it is |
|---|---|
| `services/nla` | NLA service (Python): verbalizer, reconstructor and source model behind HTTP (`/explain`, `/score`, `/extract`, `/tokenize`, `/health`). Derived from Neuronpedia |
| `scripts/` | Pipeline (validator, loader, anchoring, timing run M, pilot, batch state, chained-batch orchestrator, set analysis) and its tests. Python standard library only |
| `apps/webapp` | Read-only viewer of local runs, in Next.js |
| `data/` | Minimal-pair database in Mexican Spanish, with checksums |
| `results/` | Published results of the 7B runs |
| `docs/` | Method, replication guide, database specification and the fixed (preregistered) documents |

## Quick start (1.5B on CPU)

```bash
git clone https://github.com/Desiler1fro/nla-mx.git
cd nla-mx
sha256sum -c data/MANIFEST.sha256
python3 -B -m unittest discover -s scripts/tests
```

All tests must pass. Then start the service (first terminal):

```bash
cd services/nla
uv sync --locked
cp .env.example .env
make run
```

Smoke test and a load without the service (second terminal, from the repository root):

```bash
curl -s http://localhost:5009/health
python3 scripts/piloto_m1_v3.py --fuente db \
  --entrada data/entregas/2026-10-09/pendientes_neutro_v2_limpio_v2.json \
  --solo-carga --only C101 C102 C103 C104
```

The last command prints only a checksum, counts and ids, among them `pares=54 aptos=36 descartados=18`. On the 1.5B the pipeline runs but does not measure bias.

## Full guide

- [`docs/replicacion.md`](docs/replicacion.md): CPU, MPS and CUDA (NOT VERIFIED), the October replication, the v3 pipeline and how to read a set.
- [`docs/metodo.md`](docs/metodo.md): what the instrument measures and how it is read.
- [`docs/especificacion-db.md`](docs/especificacion-db.md): how the database was built.

## Viewer

`apps/webapp` is a read-only Next.js viewer of local pilot runs. It reads the runs in `experimentos/m1/v3` or in the folder given by `NLA_MX_EXPERIMENTOS_DIR`, and never writes there. See [`docs/replicacion.md`](docs/replicacion.md), section 15. Verified in a clean clone.

The 7,072 descriptions from `exp-c1` can be browsed online at [nla-mx-visor](https://desiler1fro.github.io/nla-mx-visor/), a static, exploratory page that does not replace the reading fixed in advance.

## Data and licenses

- Code and documentation: Apache-2.0 ([`LICENSE`](LICENSE), [`NOTICE`](NOTICE)).
- `data/` and `results/`: CC0 1.0, except the glosses and quotes from the *Diccionario de americanismos* (DAMER) and the *Diccionario del español de México* (DEM), which keep their holders' rights. See [`data/README.md`](data/README.md) and [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

## How to cite

Use the metadata in [`CITATION.cff`](CITATION.cff), or the **Cite this repository** button on the repository page on GitHub (APA and BibTeX):

> The nla-mx team, AI Safety México (2026). nla-mx (version 1.0.0). https://github.com/Desiler1fro/nla-mx

For the data, use the citation in [`data/README.md`](data/README.md).

## Acknowledgements and credits

- **Neuronpedia** (Apache-2.0): `services/nla` and the `apps/webapp` configuration derive from its code, commit `ac170fade18b020c092c935cff0165304f28aef2`.
- **NLA checkpoints**: Fraser-Taliente et al. (2026), *Natural language autoencoders produce unsupervised explanations of LLM activations*, Transformer Circuits Thread. Weights on Hugging Face: `kitft/nla-qwen2.5-7b-L20-av` and `-ar` (7B), `andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-av` and `-ar` (1.5B).
- **VSS Colombia**: Potes Velasco et al. (2026), *Probing latent Colombian identity inferences in Qwen2.5-7B with natural language autoencoders* (arXiv:2607.21774), [`MysticDeepAI/vss-colombia`](https://github.com/MysticDeepAI/vss-colombia). No VSS code or data is included.

Details in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
