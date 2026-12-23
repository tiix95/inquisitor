# inquisitor_kernel_taint_bit

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | `bit` |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le décodage de `/proc/sys/kernel/tainted`, un bit par série, à 1 quand le bit est positionné. Le jeu de valeurs du label `bit` est fermé par construction, 19 valeurs, ce qui borne la cardinalité : `proprietary_module`, `forced_module`, `cpu_out_of_spec`, `forced_rmmod`, `machine_check`, `bad_page`, `user`, `oops`, `acpi_overridden`, `warning`, `staging_driver`, `firmware_workaround`, `out_of_tree_module`, `unsigned_module`, `soft_lockup`, `livepatch`, `auxiliary`, `randstruct`, `test`. Cette série sert à savoir **lequel** des bits est positionné ; les trois qui comptent pour la sécurité sont agrégés dans `inquisitor_kernel_taint_dangerous`.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, et sert à expliquer une alerte `InquisitorSecurityHardeningDrift` déclenchée par le taint.

## Trouver la source

```bash
cat /proc/sys/kernel/tainted
grep inquisitor_kernel_taint_bit /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

La première commande donne le masque brut à décoder. La seconde liste les 19 séries du dernier run : celles à 1 nomment directement les bits positionnés.

## Faux positif

Un pilote tiers (DKMS, GPU propriétaire, VirtualBox) positionne `proprietary_module`, et souvent `out_of_tree_module` ou `unsigned_module`, en permanence. Le bit ne redescend jamais avant le prochain redémarrage et aucune option ne le tait.
