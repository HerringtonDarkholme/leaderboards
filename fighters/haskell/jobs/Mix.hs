module Mix (mix) where

import Kit

mix :: Word32 -> Int -> Word32
mix seed steps = foldl' step seed [0 .. steps - 1]
  where
    step x i =
      let y = (x .^. x .>>. 13) * 1597334677
       in (y .^. y .>>. 15) + (fromIntegral i .^. 2654435761)
