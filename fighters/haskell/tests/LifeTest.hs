module LifeTest (tests) where

import Life
import Test.HUnit

tests :: Test
tests =
  "life" ~:
    [ life 1 16 4 @?= 0x63ecb126
    , life 9 16 4 @?= 0x0d6b5feb
    , life 2026 16 4 @?= 0xcf00c721
    ]
