module BigintTest (tests) where

import Bigint
import Test.HUnit

tests :: Test
tests =
  "bigint" ~:
    [ bigint 1 5 2 @?= 0xb8b10f3d
    , bigint 9 5 2 @?= 0x0821646c
    , bigint 2026 5 2 @?= 0x9079bbb2
    ]
