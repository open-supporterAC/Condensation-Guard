# Changelog

## [0.2.0](https://github.com/open-supporterAC/Condensation-Guard/compare/v0.1.0...v0.2.0) (2026-12-29)


### ⚠ BREAKING CHANGES

* The limit for the relative humidity and the room climate state "humid_ventilation_useless" are gone. Remove that state from your automations.
* The room settings factor_preset and factor_custom are replaced by glazing and u_value. Existing rooms use U-value 2.7 until they are changed.

### 🎉 What's new

* add a dashboard card and enter windows by U-value ([4fa41f9](https://github.com/open-supporterAC/Condensation-Guard/commit/4fa41f98f331f876c7ee9dcb73479999082d1d4a))
* add condensation guard integration ([a883fb8](https://github.com/open-supporterAC/Condensation-Guard/commit/a883fb855068da1d0f788757e17ea2868cdb379f))
* raise the heating against condensation, drop the humidity limit ([8b73ef6](https://github.com/open-supporterAC/Condensation-Guard/commit/8b73ef639970fa830d275a04d904568455aee22e))
* recommend ventilating less often by default ([823675f](https://github.com/open-supporterAC/Condensation-Guard/commit/823675f92c32ff63aefa01dc85272861a26fa725))
* select "Custom value" to enter an own U-value ([4e2de52](https://github.com/open-supporterAC/Condensation-Guard/commit/4e2de526bdb269383c46ab8d295d0abe9ec41e94))


### 🐛 Fixed

* keep the U-values visible as a list ([f166290](https://github.com/open-supporterAC/Condensation-Guard/commit/f166290619739884339fac60be0587c4511bf942))
* show the card description in the user's language ([6afc448](https://github.com/open-supporterAC/Condensation-Guard/commit/6afc4487f5ebcd49061d285f53eedd12b85c0380))
