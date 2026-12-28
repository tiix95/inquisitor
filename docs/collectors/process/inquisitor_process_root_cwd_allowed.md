# inquisitor_process_root_cwd_allowed

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `home_prefixes`, `exempt_admin_homes`, `sudo_groups` dans `[accounts]` |

## Ce qu'elle mesure

Les processus root dont le répertoire de travail est le répertoire personnel d'un membre d'un groupe administratif. Ces processus ne sont ni comptés dans `inquisitor_process_root_cwd_suspicious`, ni journalisés en `warning`.

Un shell root dont le cwd est le home d'un compte qui peut déjà lancer `sudo` n'apporte rien à un attaquant qui contrôle ce compte : il peut devenir root de toute façon. La détection garde en revanche toute sa valeur sur le home d'un compte qui, lui, ne peut pas devenir root : un processus root qui travaille dans `/home/www-data` veut dire que quelque chose a dérapé. Exempter les homes d'administrateurs n'affaiblit pas le contrôle, c'est son cadrage correct.

Les règles exactes de l'exemption :

- Les groupes administratifs viennent de l'option `sudo_groups` de la section `[accounts]`, défaut `sudo, admin`. Elle n'est jamais recopiée dans `[process]` : une seule source de vérité, les deux collecteurs ne peuvent pas diverger sur qui est administrateur.
- L'appartenance est lue via NSS (`getgrnam` et `getpwall`), donc un compte servi par LDAP ou SSSD compte comme un compte local. Le groupe primaire est honoré : un utilisateur dont le groupe propre est le groupe administratif n'apparaît pas dans la liste de membres de `/etc/group`, il est retrouvé par son GID.
- Un home égal à `/` ou vide est écarté. Gardé comme préfixe, il exempterait tout le système de fichiers.
- Un répertoire temporaire est jugé en premier. L'exemption ne peut donc jamais désarmer la branche `temp_dirs` : un cwd `/tmp` reste compté dans `root_cwd_suspicious`, même si un home d'administrateur vaut littéralement `/tmp`.
- La correspondance est un préfixe de chemin exact, pas un glob : `/home/tiix` n'exempte pas `/home/tiixbis`, seulement `/home/tiix` lui-même et ce qui est dessous.
- Si `home_prefixes` est vide, l'option n'a aucun effet : il n'y a plus de branche home à exempter, et la base de comptes n'est même pas lue.

Mettre `exempt_admin_homes` à `false` rend tout home sous `home_prefixes` suspect, y compris celui d'un administrateur. C'est le réglage à retenir sur un hôte où personne ne devrait jamais tenir un shell root, un runner de build par exemple.

## Alerte associée

Aucune. La métrique n'a pas de règle dédiée et ne porte pas le drapeau d'anomalie, donc elle n'alimente pas `InquisitorAnomalyReported` : elle est la contrepartie de visibilité de l'exemption. Sur un hôte d'administration elle suit le nombre de sessions root ouvertes, et une valeur inhabituellement haute mérite un oeil même si elle n'alerte pas. Un `sudo -s` y compte d'ailleurs au moins deux fois : le `sudo` parent et le shell root en dessous partagent le même cwd.

```promql
inquisitor_process_root_cwd_allowed
```

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep 'administrator home'
ls -l /proc/<pid>/cwd
getent group sudo
getent passwd <compte>
```

Le journal du tier `fast` émet une ligne par run au niveau `info`, bornée, de la forme `root processes working from an administrator home: <N> (<repertoires>)`. Elle donne le compte et un échantillon des répertoires, pas les PID. Pour remonter aux processus, cherchez les PID root dont le lien `cwd` pointe sous l'un de ces répertoires. `getent group` confirme les membres du groupe administratif et `getent passwd` le home retenu pour un compte.

## Faux positif

Aucun faux positif connu : la série ne lève aucune anomalie. Une valeur anormalement haute signifie soit que des sessions root traînent ouvertes, soit qu'un groupe trop large figure dans `sudo_groups`. Vérifiez la liste des membres avant d'élargir quoi que ce soit : chaque compte administratif ajouté est aussi un home qui cesse d'être surveillé.
