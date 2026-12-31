module MatrixTest (tests) where

import Matrix
import Test.HUnit

tests :: Test
tests =
  "matrix" ~:
    [ matrix 1 8 @?= 0x1937b450
    , matrix 9 8 @?= 0x3716b440
    , matrix 2026 8 @?= 0x26c7cb53
    ]
