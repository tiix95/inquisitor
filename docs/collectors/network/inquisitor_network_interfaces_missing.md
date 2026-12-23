# inquisitor_network_interfaces_missing

| | |
|---|---|
| Collecteur | [`network`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `dynamic_interfaces` |

## Ce qu'elle mesure

Nombre d'interfaces réseau présentes dans la baseline mais absentes de
`/sys/class/net`. Une valeur supérieure à 0 dit qu'un lien a disparu : carte
débranchée, pont démonté, pile de conteneurs arrêtée. C'est le pendant de
[`inquisitor_network_interfaces_unexpected`](inquisitor_network_interfaces_unexpected.md).
La métrique n'est émise qu'une fois la baseline capturée.

Les noms correspondant à un motif de `dynamic_interfaces`, dans la section
`[network]`, sont retirés de la liste comparée : une interface exemptée qui
disparaît ne compte pas ici. Leur nombre reste visible dans
[`inquisitor_network_interfaces_dynamic`](inquisitor_network_interfaces_dynamic.md).

## Alerte associée

Aucune règle dédiée. La métrique ne porte pas le drapeau d'anomalie, le filet
`InquisitorAnomalyReported` ne la couvre donc pas : elle est purement
contextuelle.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep 'baseline interfaces gone'
ls -l /sys/class/net
python3 -m json.tool /var/lib/inquisitor/baseline/network.json
```

Le journal nomme les interfaces disparues. `/sys/class/net` confirme leur
absence. La clé `interfaces` de la baseline donne la liste de référence.

## Faux positif

Une interface retirée volontairement reste comptée tant que la référence n'est
pas à jour : recapturez-la avec `inquisitor baseline --collector network`.

C'est aussi le cas après avoir renseigné `dynamic_interfaces`. Les noms
exemptés sortent de la liste observée, mais ceux qu'une baseline plus ancienne
contient déjà y restent : ils sont alors vus comme disparus et comptent ici
indéfiniment. Recapturez la baseline juste après avoir posé l'option, avec
`inquisitor baseline --collector network`, pour que la référence ne contienne
plus que des noms stables.
