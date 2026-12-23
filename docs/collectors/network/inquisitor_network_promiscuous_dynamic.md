# inquisitor_network_promiscuous_dynamic

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `dynamic_interfaces` |

## Ce qu'elle mesure

Nombre d'interfaces portant le bit `IFF_PROMISC` (`0x100`) dans
`/sys/class/net/<iface>/flags` et dont le nom correspond à l'un des motifs glob
de `dynamic_interfaces`, dans la section `[network]`. Ces interfaces ne sont ni
comptées dans
[`inquisitor_network_promiscuous_interfaces`](inquisitor_network_promiscuous_interfaces.md),
ni journalisées en `warning` : les deux séries sont disjointes, chaque
interface promiscuous tombe dans l'une ou dans l'autre. Le cas type est la tap
d'une machine virtuelle branchée sur un pont, qui porte toujours ce bit sans
qu'aucun sniffer ne soit en cause. La série existe pour que ces interfaces
restent comptées plutôt que de disparaître : rien n'est caché, seul le jugement
change.

## Alerte associée

Aucune. La métrique n'a pas de règle dédiée et ne porte pas le drapeau
d'anomalie, donc elle n'alimente pas `InquisitorAnomalyReported` : elle est
purement contextuelle. Surveillez-la à la main quand le nombre de machines
virtuelles actives ne correspond plus à ce que vous attendez :

```promql
inquisitor_network_promiscuous_dynamic
```

## Trouver la source

```bash
grep inquisitor_network_promiscuous_dynamic \
    /var/lib/prometheus/node-exporter/inquisitor_network.prom
inquisitor --verbose show --collector network
ls -l /sys/class/net
cat /sys/class/net/<iface>/flags
```

Le fichier `.prom` donne la valeur du dernier run. La ligne de journal
`dynamic interfaces in promiscuous mode` nomme les interfaces concernées, mais
elle est émise au niveau `info` : elle n'apparaît qu'avec `--verbose`, que le
wrapper `/usr/libexec/inquisitor/inquisitor-run` ne passe pas. Le journal du
tier `fast` ne la montre donc pas, et il faut rejouer le collecteur à la main
pour obtenir les noms. Le fichier `flags` de l'interface nommée confirme le bit
`0x100` sans faire confiance à l'agent.

## Ce qui fait monter la série

Le démarrage d'une machine virtuelle ou d'un conteneur dont la tap correspond à
un motif de `dynamic_interfaces`. Sur un hyperviseur libvirt configuré avec
`dynamic_interfaces = vnet*`, la série suit directement le nombre d'interfaces
`vnet<N>` branchées sur un pont, donc le nombre de cartes réseau virtuelles
attachées aux machines allumées. Elle redescend à l'arrêt des machines, au run
suivant, donc dans la minute.

## Faux positif

Aucun faux positif connu : la série ne lève aucune anomalie et ne fait que
compter des interfaces exemptées. Le risque est à l'envers. Un nom exempté est
aussi un nom qu'un attaquant peut choisir : une interface qu'il nommerait
`vnet42` serait comptée ici, en `info`, au lieu de lever une anomalie. Gardez
donc chaque motif aussi étroit que l'hôte le permet, et rappelez-vous qu'un `*`
de `fnmatch` est plus large qu'il n'en a l'air. Une valeur qui monte alors
qu'aucune machine virtuelle n'a démarré se vérifie en comparant `ip link` à la
liste des machines allumées.
