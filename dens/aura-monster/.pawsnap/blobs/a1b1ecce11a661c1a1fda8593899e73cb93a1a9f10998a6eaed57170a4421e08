{
  description = "Aura Monster - hand drawn stairs climber web game by Antler & Paw Labs";

  inputs.nixpkgs.url = "https://flakehub.com/f/NixOS/nixpkgs/0.1";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" "x86_64-darwin" "aarch64-darwin" ];
      forAllSystems = nixpkgs.lib.genAttrs systems;
    in
    {
      packages = forAllSystems (system:
        let pkgs = import nixpkgs { inherit system; };
        in {
          default = pkgs.stdenv.mkDerivation {
            pname = "aura-monster";
            version = "0.1.0";
            src = self;
            dontBuild = true;
            installPhase = ''
              mkdir -p $out/share/aura-monster $out/bin
              cp index.html logic.mjs $out/share/aura-monster/
              cat > $out/bin/aura-monster <<EOF
              #!${pkgs.bash}/bin/bash
              echo "Aura Monster on http://localhost:''${PORT:-8420}"
              exec ${pkgs.python3}/bin/python3 -m http.server ''${PORT:-8420} --directory $out/share/aura-monster
              EOF
              chmod +x $out/bin/aura-monster
            '';
            meta = {
              description = "Aura Monster - hand drawn stairs climber, phone first";
              homepage = "https://antlerpaw.github.io/aura-monster/";
              mainProgram = "aura-monster";
            };
          };
        });

      apps = forAllSystems (system: {
        default = {
          type = "app";
          program = "${self.packages.${system}.default}/bin/aura-monster";
        };
      });
    };
}
