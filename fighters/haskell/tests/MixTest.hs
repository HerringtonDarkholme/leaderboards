module MixTest (tests) where

import Mix
import Test.HUnit

tests :: Test
tests =
  "mix" ~:
    [ mix 1 50 @?= 0x18d7f22c
    , mix 9 50 @?= 0xa3033a3c
    , mix 2026 50 @?= 0x8ba33c0d
    ]
