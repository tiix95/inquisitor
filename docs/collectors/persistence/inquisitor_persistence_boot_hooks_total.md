# inquisitor_persistence_boot_hooks_total

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `boot_hook_paths` et `max_hash_bytes` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre de fichiers de hook de boot et de périphérique suivis, chacun haché
et suivi sous la forme `chemin:empreinte`. Par défaut `boot_hook_paths`
couvre `/etc/rc.local`, `/etc/update-motd.d/*`, `/etc/udev/rules.d/*` et
`/etc/ld.so.conf.d/*`. C'est un inventaire : modifier une règle udev ne
change pas ce total mais fait monter `boot_hooks_changed`. Une hausse signale
un fichier nouveau dans l'un de ces répertoires.

## Alerte associée

Aucune règle ne cible cette série, et elle ne porte pas le drapeau
d'anomalie : elle est purement contextuelle. Le constat est porté par
[`inquisitor_persistence_boot_hooks_changed`](inquisitor_persistence_boot_hooks_changed.md).

## Trouver la source

```bash
ls -l /etc/rc.local /etc/update-motd.d/ /etc/udev/rules.d/ /etc/ld.so.conf.d/
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
inquisitor --verbose show --collector persistence
```

Le `ls` reproduit l'expansion de `boot_hook_paths` ; adaptez-le si l'option a
été modifiée. La baseline, clé `boot_hooks`, liste les entrées
`chemin:empreinte` de référence. `show` rejoue le collecteur sans écrire de
`.prom` ni toucher à la baseline.

## Faux positif

Aucun faux positif connu : la série n'expose qu'un inventaire brut.
