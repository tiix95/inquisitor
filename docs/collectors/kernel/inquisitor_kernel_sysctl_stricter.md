# inquisitor_kernel_sysctl_stricter

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `sysctl_expected` dans `[kernel]` |

## Ce qu'elle mesure

Le nombre de sysctl surveillés dont la valeur courante dépasse l'attendu dans la direction déclarée par l'opérateur, donc satisfait l'attente en étant plus dure qu'elle. Ils sont comptés ici au lieu d'alimenter `inquisitor_kernel_sysctl_unexpected`, et sont journalisés en niveau info, pas en warning.

Chaque entrée de `sysctl_expected` s'écrit sous l'une de ces trois formes :

| Forme | Sens |
|---|---|
| `cle=valeur` | égalité stricte, aucune autre valeur n'est acceptée |
| `cle>=valeur` | au moins cette valeur, au-dessus c'est plus dur |
| `cle<=valeur` | au plus cette valeur, en dessous c'est plus dur |

Seules les deux formes à opérateur peuvent produire un `stricter`. Une entrée en égalité stricte ne le fait jamais : toute valeur différente de l'attendue y reste un écart.

La direction est déclarée clé par clé parce que la rigueur n'est pas monotone. Sur `net.ipv4.conf.all.rp_filter`, 0 désactive le filtrage, 1 est le filtrage strict et 2 le filtrage laxiste : 1 est donc plus dur que 2. Sur `fs.suid_dumpable`, 0 interdit tout dump et 2 autorise un dump lisible par root seul, alors que 1 est la valeur laxiste. Sur `net.ipv4.ip_forward`, c'est 0 qui est la valeur dure. Un `>=` appliqué partout serait donc faux.

Dans la configuration par défaut, trois clés seulement utilisent `>=`, parce que ce sont les seules qui ont une valeur réellement plus dure au-dessus de l'attendu :

| Entrée par défaut | Ce que donne une valeur supérieure |
|---|---|
| `kernel.yama.ptrace_scope>=1` | 2 limite `ptrace` à root avec `CAP_SYS_PTRACE`, 3 ne l'autorise plus à personne |
| `kernel.kptr_restrict>=1` | 2 masque les pointeurs noyau même pour root |
| `kernel.unprivileged_bpf_disabled>=1` | voir la nuance ci-dessous |

Les autres entrées sont des boutons booléens et gardent `=`, qui dit exactement ce qu'il veut dire.

La nuance sur `kernel.unprivileged_bpf_disabled` mérite d'être connue : 1 veut dire bloqué et verrouillé, le sysctl n'étant plus inscriptible jusqu'au reboot, alors que 2 veut dire bloqué mais toujours inscriptible, donc root peut le remettre à 0 à chaud. La valeur 2 est acceptée comme `stricter` parce qu'elle bloque autant, mais elle n'a pas le cliquet. Un hôte qui tient au verrou déclare `kernel.unprivileged_bpf_disabled=1` dans sa propre configuration et reprend ainsi l'anomalie.

Si l'une des deux valeurs, la courante ou l'attendue, ne s'analyse pas comme un entier, la comparaison à opérateur est impossible : l'écart est alors compté comme `unexpected`, jamais comme `stricter`.

## Alerte associée

Aucune règle ne cible cette métrique et elle ne porte pas le drapeau d'anomalie. Une valeur stable et non nulle est normale sur un hôte durci au-delà de la politique par défaut.

La lecture utile est par clé, via `inquisitor_kernel_sysctl_value{key="..."}`, car cette métrique-ci est un agrégat sans label : elle dit combien de clés dépassent l'attente, pas lesquelles. Une baisse signifie qu'une clé est revenue à la valeur exacte attendue, ou pire en dessous, auquel cas `inquisitor_kernel_sysctl_unexpected` monte en même temps.

## Trouver la source

```bash
grep inquisitor_kernel_sysctl_stricter \
    /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
inquisitor --verbose show --collector kernel
```

Le `.prom` donne la valeur du dernier run. `show` rejoue le collecteur sans écrire de `.prom`.

Les valeurs plus strictes sont journalisées en niveau info, donc visibles seulement avec `--verbose` ou si le service tourne déjà à ce niveau. Le message porte la clé, sa valeur courante et l'expectation telle qu'elle est écrite dans l'option :

```text
security sysctl <cle> is <valeur>, stricter than the expected <attente>
```

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "stricter than"
```

## Faux positif

La métrique n'en produit pas, elle en supprime. Le cas qui l'a motivée est un hôte réglé sur `kernel.yama.ptrace_scope=2` et `kernel.kptr_restrict=2`, plus durs que le défaut Debian : il faisait monter `inquisitor_kernel_sysctl_unexpected` en permanence alors que rien n'était relâché. Ces deux clés sont maintenant comptées ici et l'anomalie disparaît.
