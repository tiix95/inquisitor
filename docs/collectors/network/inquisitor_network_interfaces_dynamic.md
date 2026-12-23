# inquisitor_network_interfaces_dynamic

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `dynamic_interfaces` |

## Ce qu'elle mesure

Nombre d'interfaces présentes dans `/sys/class/net` dont le nom correspond à
l'un des motifs glob de `dynamic_interfaces`, dans la section `[network]`.
C'est le décompte des interfaces exemptées de la comparaison à la baseline :
leurs noms ne peuvent alimenter ni
[`inquisitor_network_interfaces_unexpected`](inquisitor_network_interfaces_unexpected.md),
ni
[`inquisitor_network_interfaces_missing`](inquisitor_network_interfaces_missing.md).
L'exemption ne les soustrait pas à l'inventaire :
[`inquisitor_network_interfaces_total`](inquisitor_network_interfaces_total.md)
continue de compter toutes les entrées de `/sys/class/net`, dynamiques
comprises. La différence entre les deux séries donne le nombre d'interfaces
réellement comparées à la baseline.

Le mode promiscuous de ces interfaces est compté à part, dans
[`inquisitor_network_promiscuous_dynamic`](inquisitor_network_promiscuous_dynamic.md).
L'option vide, valeur par défaut, laisse la série à 0.

## Alerte associée

Aucune. La métrique n'a pas de règle dédiée et ne porte pas le drapeau
d'anomalie, donc elle n'alimente pas `InquisitorAnomalyReported` : elle est
purement contextuelle. Elle sert surtout à vérifier qu'une exemption fait bien
ce que vous attendez :

```promql
inquisitor_network_interfaces_total - inquisitor_network_interfaces_dynamic
```

## Trouver la source

```bash
grep inquisitor_network_interfaces_dynamic \
    /var/lib/prometheus/node-exporter/inquisitor_network.prom
inquisitor show --collector network
ls -l /sys/class/net
python3 -m json.tool /var/lib/inquisitor/baseline/network.json
```

Le fichier `.prom` donne le compte du dernier run. `/sys/class/net` donne les
noms, qu'aucune métrique ne porte. La clé `interfaces` de la baseline ne
contient que les noms non exemptés, donc la comparer à `/sys/class/net` montre
exactement ce que les motifs ont écarté.

## Ce qui fait monter la série

Le démarrage d'une machine virtuelle ou d'un conteneur dont l'interface
correspond à un motif. Sur un hyperviseur libvirt configuré avec
`dynamic_interfaces = vnet*`, la série suit le nombre d'interfaces `vnet<N>`
existantes et bouge donc à chaque démarrage et à chaque arrêt de machine. Une
série qui monte d'un coup alors que le parc n'a pas changé veut dire qu'un
motif attrape plus large que prévu : comparez les noms de `/sys/class/net` aux
motifs configurés.

## Faux positif

Aucun faux positif connu : la série ne lève aucune anomalie. Elle mesure
l'étendue d'une exemption, et c'est là qu'est le vrai risque. Un nom exempté
est aussi un nom qu'un attaquant peut choisir pour un tunnel : un motif large
comme `v*` écarterait de la baseline bien plus que les taps de libvirt. Gardez
chaque motif aussi étroit que l'hôte le permet.
