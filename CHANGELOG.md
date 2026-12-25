# Changelog

## [0.7.0](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.6.5...v0.7.0) (2026-12-25)


### Features

* **paths:** the start protocol's path is saved from the program's folder, out of it too, so a copied folder writes its own file ([b9a01cb](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/b9a01cbaaa7857685a37f36533907826e1094512))
* **site:** Merge brings a known rider's name, category, laps and payment as the site has them now, and names the groups whose riders race other laps ([fdb839c](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/fdb839ce2c9a9765c85caddc6854a058057898b6))


### Bug Fixes

* **form:** a bib typed by hand brings its start delay too while AutoShift is on, a delay typed by hand stays the rider's ([ec5bb3c](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/ec5bb3c7dda4ec32517a03c741dcd5cb95c8890c))
* **form:** a rider copied from the open list once more is the line selected for Delete, no longer his line with the bib ([95feae6](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/95feae6d0f5ad12eff7dc873df47207271b4f02d))
* **form:** a saved rider's start delay leaves the form, with AutoShift off the next rider typed got it too ([cbd3227](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/cbd3227168c41b30eb8e0aeea571220a5cdd18e6))
* **form:** a team begun by Join Team keeps the start delay its riders' lines carry, with AutoShift off too ([4f40959](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/4f409596ecc8f2234bd3bf4e6621b36ce3d141e7))
* **form:** a team joined while AutoShift is off gets its delay by the number once AutoShift is ticked, as any line does ([2f12c3c](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/2f12c3c5737836dd91014e9ecaa97f3f4d999ef2))
* **form:** a team keeps its worked out or saved start delay as the next member is joined while AutoShift is off, it went back to 0 ([3d9c3bc](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/3d9c3bc8e69d45d6914e9c95dc904a473c77d589))
* **form:** a team's start delay typed by hand stays as the next member is joined, it went back to 0 ([e389442](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/e389442dfbfb8742bf2777becd76518f338c0fa1))
* **form:** another group picked brings its own start delay while AutoShift is on, the former group's was saved as the rider's ([0b2498d](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/0b2498dc98a306813090f5d1ca81c90f7658a969))
* **form:** Get number brings the start delay too while AutoShift is on, an unpaid rider given a number is no longer saved as starting first ([e20c63f](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/e20c63f549bb5bf6216cdf744e16a150902fb68f))
* **form:** of two lines with one registration the older is selected, so Delete no longer takes out the rider's new line with his number ([fdf2234](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/fdf22342a1bf1188e017d902d66c028b0a0e7099))
* **form:** two riders who have not paid no longer read as a duplicate id in the protocol list, NOT_PAID is no bib yet ([ab59989](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/ab5998919ad2ae1fe013074d97a4ac497b5d5690))
* **merge:** a group the site renamed keeps its own first number and delay, a second group of one name takes no other's ([ea56844](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/ea56844260b68bdcb224b42c36e712156cbf3071))
* **merge:** a group without bibs on the site that is renamed there keeps the bibs and delays typed at the desk ([11530da](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/11530dac12ba7af22d55f653b5f457495c5098b3))
* **merge:** a line keeps its laps where the registration has no category on the site ([74fdab4](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/74fdab4e5608a4567c1ed7e6c8a91ca265254a6e))
* **paths:** a file picked through a link to a folder the program lies in is kept from the program, a copy of that folder no longer writes over it ([d575215](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/d575215bed97aeb2fe230d21594167e122ded8c8))
* **paths:** a file picked through a link to the program's own folder is the folder's own, a copy of the folder no longer writes over it ([a8a87eb](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/a8a87eba031960f5cb5ed73496afd44ebf0e613b))
* **paths:** a link in a path stays as it is spelt, a file on another volume stays whole, and a share that is gone is not asked at every save ([06dc8b4](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/06dc8b48e6aaa346d849d96cafb4e998e9b128ff))
* **save:** a start protocol file picked inside the program's folder goes along with a copy of it, so the next event no longer writes over this one's ([7faf34c](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/7faf34ca4bd4f7482e75829376ba0900d50e8d3a))
* **site:** a start list sent to an address that redirects says which address to put there, not HTTP 422 about the list ([6bdd64a](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/6bdd64ae1af0ae611de73cab7a83a5fa6581fd77))
* **site:** Merge keeps a group's own first number and start delay when the site gives it other laps, its riders were started at zero ([671728c](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/671728ca7d43166178bae1036d0cde3c0ad08b8c))
* **site:** Merge wipes nothing the site leaves blank and joins no two chip ids of a line it brings up to date ([af89b1a](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/af89b1a36a7f0c5a6c15b6db43657bd901054e12))
* **site:** the automatic upload runs off the window's thread, so a link that carries nothing no longer stops the desk for ten seconds of every 25 ([069341d](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/069341de7fbd61d4eed0e4679232740b8eb9b12c))
* **site:** the message after Merge counts the riders brought up to date in the open list and names the new ones to check ([bc2ea65](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/bc2ea65ec4485fc6cf04c78c375019425d924903))
* **site:** two desks whose folder was copied no longer replace each other's list on the site: the one behind is told to clear its Device ID ([606b105](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/606b1054dfe2b4e18ecdf95888c2252c972d7b84))
* **upload:** a backup of the list tried last, saved before its first send, is sent: every try went at revision 0 and was refused ([a2615d7](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/a2615d7a4eac4f150e182cba8d46e9046a4d4a4d))
* **upload:** a backup that cannot be written no longer raises the upload's counter with every try ([30f8dd1](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/30f8dd13ca736d9c19300ddc25ab0ead214888ce))
* **upload:** a desk without a network no longer climbs past the other desk's list and replaces it: tries raise the counter only for a changed list ([abd62ec](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/abd62ecbc101e42a7fdadab024c7ff2e8fc453f3))
* **upload:** the FTP upload goes to the port the address names, and a server that does not answer is given up after ten seconds ([b26b5e4](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/b26b5e41f54b1de3d06987715915e32be44190c8))


### Documentation

* **readme:** loading from the site is told by the window's own fields and buttons, with the site's address of today ([eb937a9](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/eb937a9e7b83d2afc263c8fc00119ce4ced329ea))
* **specs:** of two lines with one registration the one still without a bib is selected, else the older ([d0f0039](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/d0f0039ee65954713735be4e908d3165c32430e2))
* which desk clears its Device ID once both have sent, and what the settings keep of a picked file ([cf73e54](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/cf73e54c78c5467e0fdc640feedd3a9575324bb0))

## [0.6.5](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.6.4...v0.6.5) (2026-11-26)


### Bug Fixes

* **backup:** a backup saved back as UTF-16 by Notepad or PowerShell loads, not an empty start ([dcad415](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/dcad4151d0d1c5996b8955dec94af4a4c48c38b7))
* **site:** a desk behind the site's revision of its start list takes that revision and sends again at once ([e881c1f](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/e881c1f33e29d00b8578dd280cd53f6bbd98628f))


### Documentation

* the agent guides say docs, perf and revert commits are released too, as release-please lists them ([eb386d8](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/eb386d82a47a7b964768c992725ff20b4cc54393))

## [0.6.4](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.6.3...v0.6.4) (2026-11-25)


### Bug Fixes

* **release:** the release check tells gh which repository it asks about, as it has no checkout ([cff4b83](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/cff4b83f636acd7c8ab620b278c26370df30a7da))

## [0.6.3](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.6.2...v0.6.3) (2026-11-25)


### Bug Fixes

* **backup:** a backup saved back by Notepad with a byte order mark loads, not an empty start ([86fc91a](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/86fc91ad65c176a040cae326ce676896cec374bf))


### Documentation

* **backup:** say which editors write the byte order mark the backup is read past ([c26b410](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/c26b410bf2917bf6e8effa8e099b1b471c6dae3b))

## [0.6.2](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.6.1...v0.6.2) (2026-11-24)


### Bug Fixes

* **duplicates:** a mail after a leading space or a tab is still compared ([69e2469](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/69e24692aae43d3afa651d5ddc9f3674ab6facf9))
* **duplicates:** two riders who left a field empty are no repeat of each other ([ef542eb](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/ef542ebaa1efb1d87946900a9730586ea4f2bd8c))
* **numbers:** a relay team's stage riders keep their bibs from Get number ([a857b64](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/a857b6491e7924f6f27c4648015d4eb32640a10a))
* **numbers:** Get number walks only the group's own bibs, however many stages a line names ([d0a81e5](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/d0a81e5b6dcef2603804d44a7b4133285b117a39))
* **save:** a backup that cannot be written is said and the save goes on, and no upload goes out unsaved ([b62317d](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/b62317dd80eb4df6d3021587276f8dce1607bc59))
* **save:** a start protocol file that cannot be written is said, and the Auto upload to the site still goes ([3f32afd](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/3f32afde976b74407ee06c1e703c8e32b7c0f54d))
* **site:** an answer cut short is a connection error the automatic upload retries ([a0f2320](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/a0f2320dc5944742bdb31f6b30b126c4fa28d90e))
* **upload:** a long upload status wraps instead of widening the window past a laptop screen ([7a6c835](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/7a6c835475bb372e56ab0d2d63b90ca148dfad16))
* **upload:** staying after a backup that cannot be written keeps the upload owed to the site retrying ([ba9dc29](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/ba9dc29d10fcfb1ab83d238b21b562f0f460b112))
* **upload:** the FTP upload sends nothing when the start protocol could not be written ([5b379ed](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/5b379ed680f29342e7a32b6bfc6f951d815100f5))


### Documentation

* **site:** the HTTPException clause names the answers it takes, a malformed one too ([a88e5c4](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/a88e5c4922c727d52a26260733db0ab216d58f73))
* **skills:** an answer cut short is an HTTPException, and a file the program writes can fail ([24bdb5a](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/24bdb5a97cc8d9bd2071c4190a281c2fd5521685))
* **spec:** relay bibs, an empty field in the duplicate check and a start protocol file that cannot be written ([07c0728](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/07c0728a647c4e2f4df4a56e9ea3b6e13d92b44e))

## [0.6.1](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.6.0...v0.6.1) (2026-11-07)


### Bug Fixes

* **ci:** restore the macos release asset, lost to a retired runner label ([711eb35](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/711eb3548a3b5f485203e6644c30f2c9b5e86f10))

## [0.6.0](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.5.1...v0.6.0) (2026-10-30)


### Features

* **form:** edit a rider's chip ids next to the site entry ([7df7297](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/7df7297533849e39f6ac21bdb28a9bfad90cce13))
* **form:** name the loaded lines whose chip ids hold a foreign character ([403cc72](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/403cc72f64c3e76aac051d0260c52713c5ef18c1))
* **form:** stop a save on a chip id typed in another keyboard layout ([05ec781](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/05ec781bc75cdfe3851eda981961fa2e4337f21a))
* **protocol:** bind each relay rider's chips to their own stage bib ([1c111b1](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/1c111b1878fc4db950a7a27b594a0b1b282c43b0))
* **protocol:** flag protocol lines whose chip ids no reader can use ([efc2afc](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/efc2afccac5ea3398d9b4cced5c3906395b6e8ca))
* **protocol:** keep each rider's chip ids in field 11 ([8af0c30](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/8af0c30851083483f8414b20fb48918c28bccb8f))
* **protocol:** report a chip id used on two protocol lines ([fcf67c1](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/fcf67c1df64f65fd88c02a864ade2ae532bc0d53))
* **search:** find the rider who carries a scanned chip id ([0960f2c](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/0960f2c5c66899255dcec80f5482a4581338ff01))
* **team:** carry every member's chip ids into the team line ([8d2731f](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/8d2731fe720d644989c7b32a6311162cd596f9ba))


### Bug Fixes

* **form:** carry only freshly typed chip ids into a rider, on every way of opening one ([0627b97](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/0627b976cc7ddefa79b66c1ca003bc2f0c92e8a3))
* **form:** check field 11 of a loaded line only where the line has one ([049a5dc](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/049a5dc4e8673584a56912442ed61f5f092be2d5))
* **form:** count as typed only the chip ids the filled field did not have ([dfb39bd](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/dfb39bdf474398a75df56ca250884bb98cd6d0c1))
* **form:** drop typographic punctuation from chip ids instead of refusing them ([b282bab](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/b282bab07abff1981d9dfa2c21b6cf0335772c88))
* **form:** end filled-in chip ids with a separator so the next scan stays apart ([971a5d9](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/971a5d92ac87cdccbc35b6a7e804fe0a3a6346bc))
* **form:** ignore invisible characters in chip ids and name a foreign one ([9b9e9e7](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/9b9e9e72e408bf455ec5852ae2ade374fe24cb9a))
* **form:** keep a tag scanned before the rider is opened, and say so ([3882ea6](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/3882ea6022908cdf768d936c5f92edfaff2fe582))
* **form:** keep cleaned chip ids as the registrar's until saved ([8c29104](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/8c291044727394b3e0607193c9804c07f9e026a9))
* **form:** leave out a rider's own chip scanned before the line was opened ([e0c3160](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/e0c3160ea7fc8a1174ba714c0f9eacad719978fb))
* **form:** make only spaces and full-width forms plain in chip ids, not every look-alike ([e682b85](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/e682b8500841888332d842749f4233b7ab7f291a))
* **form:** name chip ids scanned before opening a relay instead of guessing the rider ([42b74f4](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/42b74f4981bee6382bbd529f0109813aebbfdd58))
* **form:** name every kind of character the loaded-list warning is about ([22b0984](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/22b0984a4e10095544ab21fca9e6af9bd9bbbe6c))
* **form:** separate a chip id at the cursor when a reader ends it with Enter ([0662883](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/06628838080e4161b82d03e0f757c0977212edc2))
* **form:** show a dropped repeated chip id before saving ([9695dac](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/9695dac9c5eabc5acae0cb2bbd2837100938c563))
* **form:** show cleaned chip ids before saving instead of guessing at spaces ([2885bcd](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/2885bcdf4bc4fde04e07784a005c2872d855214c))
* **form:** show two ids that only a zero-width space kept apart ([058e0c4](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/058e0c46360bf50dbaeaf48fa401c612fcfabf58))
* **protocol:** flag a relay rider past the last stage even when its chip repeats ([3a3d515](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/3a3d5157b93884d0577534925ba00f275ca465b5))
* **protocol:** flag any character outside ASCII in a copied chip field ([a9db2a4](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/a9db2a41f2da648c2d584fd2216083452af97679))
* **protocol:** flag full-width chip ids in lines copied verbatim ([35e6386](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/35e63862d823955a5ee3cc53e5bb1687b8a8aa1b))
* **protocol:** name a chip on two bibs instead of moving the selection to it ([5f3d5d6](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/5f3d5d69c66ac49ddd33e89bdefecabaf36a9b44))
* **protocol:** name the line with chip problems instead of selecting it ([10233ac](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/10233ac1c6e72dc8c1c0341df510f4d435fa573f))
* **protocol:** read two whole chip ids pasted with a space as two ([745f197](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/745f19722fc288e4bf10aaad1325f968f7c433b4))
* **protocol:** report a chip only when it is on the lines of two different bibs ([7632cb7](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/7632cb79f9a4c53e9bf319f0042b42efbc3fc01f))
* **protocol:** report one chip listed for two riders of a relay ([ae6fd9f](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/ae6fd9f4f46de4f7692d2a764379aebd28b22fb7))
* **protocol:** write a foreign chip id as typed rather than as another id ([708c9b6](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/708c9b6e83596851194d1a04afe4deff87ca900a))
* **protocol:** write an empty chip field for a team without chips ([21abb12](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/21abb121f53f4f78b62670c12ba1cfbfd4ef0b87))
* **search:** leave chip ids out of the scripts the list is said to hold ([acfee8b](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/acfee8bd165296f9f5a1be3363e96fd88a024fe7))
* **search:** leave chip ids out of what Find matches ([555b5b0](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/555b5b0f88ed3476d4c5edf0fa086cb96f0ad21c))
* **search:** treat a query shorter than eight characters as a bib, not a chip ([a0e9041](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/a0e9041fd0ac38ec11bdfdf0a44d8df68d0ab8e9))
* **team:** count a relay's members joined by &lt;br&gt; in any case ([b017c07](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/b017c07b1d005be90e05f27934a3d630cb1bb633))
* **team:** count a site relay's members when a member is added ([9e6ce67](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/9e6ce67474a1ab3493b7f9533263d43cc433a0b2))
* **team:** give chips typed before the first member to that member ([e084a7d](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/e084a7dd84e1e798199815960e490231d8395950))
* **team:** give ids typed before adding a member to the member added last ([ee3e7b1](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/ee3e7b11c259de664f57819b5d184a4f18f34228))
* **team:** join a member's chips to those scanned ahead for that member ([8fda9da](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/8fda9da42df1c0b72d20f3b5eb061c182b37a928))
* **team:** keep a team's chip ids as typed so the save still checks them ([3f079a1](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/3f079a1e3e70e5c1e87e093a8927ff42e6547677))
* **team:** keep the team's stage count when a member is added ([f95d13d](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/f95d13d3abd56803fa7fdf6cd3b12159f770df5b))
* **team:** leave a repeated chip id to the save check instead of dropping it ([cd34d83](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/cd34d8313d2ba1cd92d5bf5f433487c7d0c008e5))
* **team:** leave a rider without chips empty instead of a dash the next scan sticks to ([3b7baa9](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/3b7baa9b606cae4df1ed9bdb7c0df53dec2c23c3))
* **team:** place an added member by the team's size, not by its chip field ([4cd974a](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/4cd974af88cddc9592f7bf5425dd22f107f1de86))
* **team:** point out chip ids typed before a member was added when the rider is unclear ([8f2811c](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/8f2811c583cdf09c514c70c0cda9358b73bee74f))
* **team:** start a new team from its own stage and count only named members ([d0e93e9](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/d0e93e925920923ca26ebbe0893c19d945143ac4))
* **team:** write a rider without chips as a dash so stages never shift ([898ed69](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/898ed69927a5563a38d889fe8de9e07059b07a3f))


### Performance Improvements

* **form:** read only field 11 when checking a loaded list ([da70f15](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/da70f1539e0c6a383a86fbc5f8469e1e9e0d41cd))
* **protocol:** find chip problems and chips on two bibs in one pass ([3030a23](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/3030a232c1fae844f3d1eadb86ed22dca83a5c8b))
* **protocol:** look at a line's riders only when it is a relay ([0b1437d](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/0b1437dca212e7e178abdb2a21359ea862d78d7f))
* **protocol:** read the protocol list once for the duplicate checks ([e680161](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/e68016143555feb30d3dd248f434c0e1ad020357))
* **search:** make the chip id of a Find query once per search ([9523e16](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/9523e1664b185afe0522dfbb3c5d9fd91779f945))


### Documentation

* describe the chip checks and rider groups as built ([9aeac71](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/9aeac7179ddbf842ee47a74e07799e16630ba319))
* describe the chip field of the start protocol line ([b1faa26](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/b1faa260f1a82adb14947e49d0fca79be984dd03))
* drop set_chips from the plan, since nothing needs it ([b5f193f](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/b5f193f182a5dda541570475720960e6bdc59534))
* drop the dash from the description of a rider without chips ([1e093ee](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/1e093eec26678fe8874ee05c1d561c3de1a60dcd))
* keep a chip id typed in groups of four as one id ([344ef1b](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/344ef1b5bfe52e9d5a9649395062b5f7eda46035))
* let a desk reader's Enter separate chip ids ([1d48cbd](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/1d48cbd8306b6d7b0f3c32754eae59b62f523b00))
* plan the chip field of the start protocol line ([696fe97](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/696fe97a70f2f4137689a0752120b1d72f1c8679))
* say exactly what lights the chip indicator ([355165b](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/355165bdb90760405dbff6c1d059b34b950a8676))
* say where an added member goes when the team lists more riders ([eed001a](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/eed001ab4fd962882251d76a91e2d0a5eeaaa00d))
* say which characters stop a chip id and which are dropped ([0a14193](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/0a14193d404386103d4bcfbb19969d1d3df01d40))
* specify keeping each rider's timing chips on the start protocol line ([2e94aa9](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/2e94aa9f15ab570ab2d2795c223d484a509a043f))
* stop a save on a chip id typed in another keyboard layout ([1c2c4c3](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/1c2c4c38fbf8a16d2ff26fa8f253c9ebcf916276))

## [0.5.1](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.5.0...v0.5.1) (2026-10-27)


### Bug Fixes

* keep text separators from shifting registration references ([2e207bd](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/2e207bdf072c30f119997d9e83cd689e9d0b212e))
* keep the issued team bib when adding a member ([d8cf61e](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/d8cf61e47e8d93959987de249c130c9dcfa45867))

## [0.5.0](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.4.1...v0.5.0) (2026-10-26)


### Features

* keep the site registration on every start protocol line, through the form, teams and merges ([d0029bf](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/d0029bf182224785d63e262a605d1901279fb332))


### Bug Fixes

* keep the laps field in a line saved for a group without laps ([0d9781c](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/0d9781c15e69b1d50b4a46339554bfa221e662e4))
* link an old line to a site registration only when the name match is one-to-one ([f689a7f](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/f689a7f54b9fd87ce9b14f2f176e241736db511b))


### Documentation

* adopt a constitution for spec-first changes ([a5fdbe8](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/a5fdbe855a9823fa5c8a21c85ca73935102f6eaf))
* describe the start protocol line, the backup and the site exchange as they work today ([ba0200b](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/ba0200b2c3142c75d33cd05a9bed4864b5b90e77))
* show the site registration as a form field and keep it on both lists ([d9e9ab5](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/d9e9ab55bc91a5d7eb799fdf6f51c3de464db0dd))
* specify keeping the site registration on every start protocol line ([25f6a28](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/25f6a28c842b1745db282adca50ab256c2d2bd35))
* write the reference field even when empty, and never merge two references by name ([194be5b](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/194be5bdb38f75209e59e3ebeb3fd9cd67efbc07))

## [0.4.1](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.4.0...v0.4.1) (2026-10-11)


### Bug Fixes

* resolve runtime files beside the portable application ([fa0e814](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/fa0e81497fd1666b5cb457d4c950f4fab1f5fc3e))


### Documentation

* clarify portable runtime paths for coding agents ([d99c84a](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/d99c84a57bc228c59626bd2f80b572ea37f8ec0a))

## [0.4.0](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.3.1...v0.4.0) (2026-10-09)


### Features

* show participants who have not paid, marked NOT_PAID in the bib column ([1b2f6c8](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/1b2f6c8e376158b7479ef5830398835e835e7aab))

## [0.3.1](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.3.0...v0.3.1) (2026-10-03)


### Bug Fixes

* keep additional info from splitting protocol records ([f03392d](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/f03392d136669b9216d86404b0f813fcb1f56774))
* preserve participant additional info in start protocols ([f953433](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/f953433c24475b421d47883e87f6ebb9eba51cd0))

## [0.3.0](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.2.3...v0.3.0) (2026-09-19)


### Features

* cover the kazakh alphabet and accented latin in search ([059057d](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/059057d4ccf6f644618a9e77eb0aae1705fde23e))
* find riders by transliteration in either direction ([ed8d6be](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/ed8d6be6c8d4f967593df2729da9d899c6eb2f66))


### Bug Fixes

* call an accented latin letter latin on the debug line ([b78056b](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/b78056b4efebd5fcdb1076c48340667180d36b5c))
* keep digits out of the run collapsing so bib 11 is not bib 1 ([0b1dab4](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/0b1dab43e658fde602e585666c8e29c96e1a5ee3))
* match a name across its alternative latin spellings ([07fdaa3](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/07fdaa3e2e74d948bf38ebfbc81362769ab64062))
* name only the scripts the debug line can tell apart ([4e43333](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/4e433339a4007e50abb7e979eb75da395e5b0441))


### Documentation

* forbid ai credit lines in commits, prs and comments ([05828b6](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/05828b6032755d7de9f0b1ba490da1d9814e3919))

## [0.2.3](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.2.2...v0.2.3) (2026-09-15)


### Bug Fixes

* rebase the autoshift first bib when the site moves the range ([1094ccc](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/1094ccc7e281c55bf01b9ababe9c887035ccdebe))
* rebase the first bib only when the interval actually moved ([6792bad](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/6792bad44e0e8f613e3930d0288c3d7c64b08062))
* refresh a group bib range from the site on every download ([6ae1e75](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/6ae1e757a1be1d69327110305b2e40e9e60ae18c))
* refresh every row of a duplicated group, not just the last ([a0f4583](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/a0f4583db54466e1273ccd8e97a29f26718068f9))


### Documentation

* read the ci check status, not the empty conclusion field ([718eb5e](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/718eb5e16b6999943d644597dfdca25659ec083c))

## [0.2.2](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.2.1...v0.2.2) (2026-09-04)


### Documentation

* take the CI verdict from the rollup, not the lagging checks list ([dfc148d](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/dfc148d2098479808f54e58ad43606a79ca77c3f))

## [0.2.1](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.2.0...v0.2.1) (2026-09-02)


### Documentation

* record how to work in this repo for coding agents ([1d23e85](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/1d23e851c143fea6f41bf6ea37efdbdecdc5289a))

## [0.2.0](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.1.6...v0.2.0) (2026-08-20)


### Features

* add auto upload of the start list to the site ([0712ec1](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/0712ec1a544f88d60c5c67af8462dcde76bddd19))


### Bug Fixes

* clear the auto send status when a backup is loaded ([3cdaec4](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/3cdaec4d6baec2ba6ab3e97280f32562ec3918ee))
* drop a queued upload when another backup is loaded ([dbae90b](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/dbae90b63f778bce4c6ca4077b3653d9acef4f7f))
* keep the auto upload from moving the protocol selection ([e1d3424](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/e1d3424af49233668f1b2655a02ac985b6d851f5))
* keep unsent edits pending until the site is configured ([f93a285](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/f93a285d79cc017cd1287999490c0361436cedf4))
* reject a malformed site response instead of raising in a slot ([45b9abb](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/45b9abbd4974c90d1b7fb5ae09735113db681e24))
* retry a failed upload on a timer instead of on the next edit ([cdaeecd](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/cdaeecd732b632720507c48f93dbc8b713693678))
* save the typed shift values rather than a group override ([e9def0b](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/e9def0b5d9b163f95bd622cc92c53d50e323de60))
* stop a group time shift override from leaking to other groups ([82a1203](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/82a1203a8439bed16455b080cf89e42b92559b1e))
* stop autoshift from clearing the first number and delay ([b17db48](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/b17db483063c5a9594a52e0581d9a8ec700e7664))
* turn a dropped connection into a message instead of a crash ([90cf619](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/90cf619476313d9c39c1d4aaa59d30542b086444))


### Documentation

* correct where the auto send status is shown ([35e70e4](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/35e70e47e4150fd9e5ad8391955a445e14cc4bce))

## [0.1.6](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.1.5...v0.1.6) (2026-07-27)


### Bug Fixes

* keep the macos bundle file name free of spaces ([85d7fc3](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/85d7fc3baf608ebcefa9336c0c5e09056ae83f0c))

## [0.1.5](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.1.4...v0.1.5) (2026-07-27)


### Bug Fixes

* give the macos bundle a proper identifier and version ([741e6d0](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/741e6d08603c919bfacafd7166e6567ddfa22ffc))
* show the full app name in the dock and task switcher ([cdc2f68](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/cdc2f68a7fea41c0874bf07074f43a2f9217f768))

## [0.1.4](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.1.3...v0.1.4) (2026-07-25)


### Bug Fixes

* keep uv.lock in step with the released version ([5f5e084](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/5f5e0843c77ddf738ec91ca9942dfff8e14ac146))

## [0.1.3](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.1.2...v0.1.3) (2026-07-25)


### Documentation

* explain how to run the app from a release ([4e2cddb](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/4e2cddbc047236a36e98991d82cb6cab55a5d6c2))

## [0.1.2](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.1.1...v0.1.2) (2026-07-22)


### Bug Fixes

* embed the app icon in the macOS build ([ff6ef69](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/ff6ef699446dc4ed436ba373574ecd41154af6e9))

## [0.1.1](https://github.com/dchernykh1984/StartProtocolMakerPython/compare/v0.1.0...v0.1.1) (2026-07-21)


### Bug Fixes

* reliable release builds (linux-aarch64 on ubuntu-24.04, drop Intel macOS) ([0983eb5](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/0983eb582d019d8783f23520ae0dad1a3f406e9f))

## 0.1.0 (2026-07-21)


### Features

* cycling HTTP site integration for participant list download ([7ca8123](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/7ca8123feccfba1b2996ea71d4a59a4913ded761))
* migrate participants API to /api/v1/participants/ with competition_token ([#15](https://github.com/dchernykh1984/StartProtocolMakerPython/issues/15)) ([c47ee6a](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/c47ee6ad9695fba5235285edcf0a773ac16defae))
* persist a strictly-increasing client_revision counter for start-list uploads ([5438395](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/54383955851f643ffff8ca5939d1a2be4bec8035))
* port StartProtocolMaker from C++ to PySide6 ([49e8c8f](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/49e8c8fe84fede82f9399d6cf95de5f6fa5bd75f))
* resolve app data next to the executable for portable builds ([be403b5](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/be403b5820250de88dacdbe60ce6f79aac0b14ff))
* send a monotonic client_revision with start-list uploads ([6533af4](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/6533af49cb452348e2cae4378e1e4c27a042f9d5))
* send the start list to the site by token and device id ([40fa0bd](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/40fa0bd1cad7de8265aa4842006a230cb6a9ae28))
* set app name and icon at QApplication level for dock/taskbar ([1cb6590](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/1cb6590856c1b1e23408f98f273022da08e8331b))
* sync participant groups when loading from the site ([521ffd0](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/521ffd08c6191a6a31a9048b9cf0773d5b72d634))


### Bug Fixes

* carry each group's bib range from the site into the numbers list ([7aef163](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/7aef163e0209f4e84d983438284c5a82f3639305))
* clear groups on Replace when the site returns an empty group list ([e2d694a](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/e2d694a48e0daf4e3b80d944eb75c64d9cdd1ffe))
* compute ns_name before resetting argtypes ([da2e127](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/da2e1279416028a5ebca8ea564a996fdf07863cc))
* persist and restore First Number, Delay per number and AutoShift on backup save/load ([a20e8c2](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/a20e8c2fb0bf87a28e41b4b30a73596262f750d2))
* resolve dev data path against the working directory ([8b729f5](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/8b729f56e75a769bff032c3333bfcf820239fd84))
* restore C++ parity for parsing, backups, mail check, and FTP upload ([11c6e19](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/11c6e191179b995f557766ae40ea75d415b35f9f))
* show error dialog on save when output directory does not exist ([cff0d4a](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/cff0d4aec8d72b545d011f80632805f7d13b6a6a))
* sync groups on Replace even when the site has no participants ([233fed3](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/233fed37be167046ea1acbd307c7d4c92bdcf293))
* use participant_names/birth_years/cities for relay entries from API ([6426351](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/64263511b2741d8bb882e61d8f6de3d972b8c2ce))
* use Path to join backup folder and filename ([dd37b46](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/dd37b4629ac94b2628b21f24d5007016809a51fc))
* write output files as UTF-8 instead of cp1251 ([90c114b](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/90c114b0344c901a9f43af9e9d97047bc3782b08))


### Documentation

* add contributing guidelines to README ([edc0764](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/edc076433a337285059fe55c13f8a2631cd08176))
* add Running the application section to README ([0aa0029](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/0aa00298d34b24902bf4dc21b3afa71eabeeddd5))
* add setup instructions to README ([a562b9d](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/a562b9d889b6996502e48523c204c4cfb31e1fc7))
* document pre-commit setup and manual run command ([e903e33](https://github.com/dchernykh1984/StartProtocolMakerPython/commit/e903e33e70e46823c8436e1f6f055a0b578268ef))
