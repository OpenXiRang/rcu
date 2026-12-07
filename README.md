<div align="center">

<h1>rcu</h1>

<a href="https://github.com/Tape-Out/xrspec"><img alt="spec" src="https://img.shields.io/badge/spec-v0.3-2E3440?style=flat-square"></a>
<img alt="lang" src="https://img.shields.io/badge/lang-BSV-4C6A92?style=flat-square">
<img alt="bus" src="https://img.shields.io/badge/bus-flat-5E81AC?style=flat-square">
<a href="LICENSE-MIT"><img alt="MIT" src="https://img.shields.io/badge/MIT-5E81AC?style=flat-square"></a>
<a href="LICENSE-APACHE"><img alt="Apache-2.0" src="https://img.shields.io/badge/Apache--2.0-6D8CB5?style=flat-square"></a>
<a href="LICENSE-MULAN"><img alt="MulanPSL-2.0" src="https://img.shields.io/badge/MulanPSL--2.0-8FC6D6?style=flat-square"></a>

<sub>Gating, dividers, reset sequencing, clock failure detector and KEY write lock in one module.</sub>

</div>

<hr>

<h3>Configuration</h3>

<div align="center">
<table>
<tr><th align="center" valign="middle"><small>Knob</small></th><th align="center" valign="middle"><small>Default</small></th><th align="center" valign="middle"><small>Type / Domain</small></th><th align="center" valign="middle"><small>Description</small></th></tr>
<tr><td align="center" valign="middle"><small><code>domains</code></small></td><td align="center" valign="middle"><small><code>4</code></small></td><td align="center" valign="middle"><small><code>[1, 16]</code></small></td><td align="center" valign="middle"><small>Parameter domains</small></td></tr>
<tr><td align="center" valign="middle"><small><code>pll</code></small></td><td align="center" valign="middle"><small><code>False</code></small></td><td align="center" valign="middle"><small><code>bool</code></small></td><td align="center" valign="middle"><small>Feature toggle pll</small></td></tr>
<tr><td align="center" valign="middle"><small><code>cfd</code></small></td><td align="center" valign="middle"><small><code>False</code></small></td><td align="center" valign="middle"><small><code>bool</code></small></td><td align="center" valign="middle"><small>Feature toggle cfd</small></td></tr>
<tr><td align="center" valign="middle"><small><code>lock</code></small></td><td align="center" valign="middle"><small><code>False</code></small></td><td align="center" valign="middle"><small><code>bool</code></small></td><td align="center" valign="middle"><small>Feature toggle lock</small></td></tr>
</table>
</div>

<details>
<summary><sub>Register Map</sub></summary>

<br />

<div align="center">
<table>
<tr><th align="center" valign="middle"><small>Offset</small></th><th align="center" valign="middle"><small>Register</small></th><th align="center" valign="middle"><small>Description</small></th></tr>
<tr><td align="center" valign="middle"><small><code>0x000</code></small></td><td align="center" valign="middle"><small><code>gate</code></small></td><td align="center" valign="middle"><small>clock gate per domain</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x004</code></small></td><td align="center" valign="middle"><small><code>rstn</code></small></td><td align="center" valign="middle"><small>reset release per domain</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x010</code></small></td><td align="center" valign="middle"><small><code>div</code></small></td><td align="center" valign="middle"><small>divider per domain</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x060</code></small></td><td align="center" valign="middle"><small><code>pllcfg</code></small></td><td align="center" valign="middle"><small>pll configuration</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x064</code></small></td><td align="center" valign="middle"><small><code>cfd_cfg</code></small></td><td align="center" valign="middle"><small>clock failure detector configuration</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x068</code></small></td><td align="center" valign="middle"><small><code>cfd_sts</code></small></td><td align="center" valign="middle"><small>clock failure detector status</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x070</code></small></td><td align="center" valign="middle"><small><code>key</code></small></td><td align="center" valign="middle"><small>write lock key (0x5243554B unlocks)</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x074</code></small></td><td align="center" valign="middle"><small><code>lock_sts</code></small></td><td align="center" valign="middle"><small>write lock status</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x080</code></small></td><td align="center" valign="middle"><small><code>irq_raw</code></small></td><td align="center" valign="middle"><small>raw interrupt status (bit 0 pll_chg, bit 1 cfd_fail)</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x084</code></small></td><td align="center" valign="middle"><small><code>irq_en</code></small></td><td align="center" valign="middle"><small>interrupt enable mask</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x088</code></small></td><td align="center" valign="middle"><small><code>irq_sts</code></small></td><td align="center" valign="middle"><small>masked interrupt status</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x08C</code></small></td><td align="center" valign="middle"><small><code>irq_clr</code></small></td><td align="center" valign="middle"><small>write 1 to clear interrupt status</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x090</code></small></td><td align="center" valign="middle"><small><code>irq_set</code></small></td><td align="center" valign="middle"><small>write 1 to inject software interrupt</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x0F4</code></small></td><td align="center" valign="middle"><small><code>arch_id</code></small></td><td align="center" valign="middle"><small>architecture identifier</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x0F8</code></small></td><td align="center" valign="middle"><small><code>cap</code></small></td><td align="center" valign="middle"><small>hardware capability mask</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x0FC</code></small></td><td align="center" valign="middle"><small><code>version</code></small></td><td align="center" valign="middle"><small>IP revision identifier</small></td></tr>
</table>
</div>

</details>

<hr>

<h3>Usage</h3>

```console
$ ran lint rcu
$ ran test rcu
$ ran export rcu -f rdl
```

<hr>

<h3>License</h3>

Licensed under [MIT](LICENSE-MIT), [Apache-2.0](LICENSE-APACHE), or [MulanPSL-2.0](LICENSE-MULAN).
