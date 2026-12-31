module Shapes (shapes) where

import Control.Monad (foldM)
import Control.Monad.ST (runST)
import Data.Vector qualified as V
import Data.Vector.Mutable qualified as M
import Kit

data Shape = Adder !Word32 | Scaler !Word32 | Turner !Word32 | Counter !Word32 | Mixer !Word32

shape :: Word32 -> Shape
shape x = case x `mod` 5 of
  0 -> Adder x
  1 -> Scaler x
  2 -> Turner x
  3 -> Counter x
  _ -> Mixer x

-- | What a shape answers, and what becomes of it.
hit :: Word32 -> Shape -> (Word32, Shape)
hit x = \case
  Adder state -> let new = state + x in (new .>>. 3, Adder new)
  Scaler state -> let new = (state .^. x) * 31 in (new .>>. 5, Scaler new)
  Turner state -> let new = rotateL state 5 + x in (new, Turner new)
  Counter state -> let new = state + 1 in (new * x, Counter new)
  Mixer state -> let new = (state + x) .^. state .>>. 7 in (new .>>. 1, Mixer new)

shapes :: Word32 -> Int -> Word32
shapes seed steps = runST do
  everybody <- V.thaw (V.fromList (map shape rolls))
  let strike x _ = do
        let at = fromIntegral (x .>>. 12 .&. 1023)
        (answer, new) <- hit x <$> M.read everybody at
        M.write everybody at $! new
        pure $! (x * 1664525 + 1013904223) .^. answer
  end <- foldM strike start [1 .. steps]
  M.foldl' (\x one -> x * 33 + fst (hit 1 one)) end everybody
  where
    (rolls, start) = runState (replicateM 1024 roll) seed
