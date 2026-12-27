{
  description = "PawSnap - original snapshot-based version control by Antler & Paw Labs";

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
            pname = "pawsnap";
            version = "0.1.0";
            src = self;
            dontBuild = true;
            installPhase = ''
              mkdir -p $out/bin $out/share/pawsnap
              cp pawsnap.py $out/share/pawsnap/
              cat > $out/bin/paw <<EOF
              #!${pkgs.bash}/bin/bash
              exec ${pkgs.python3}/bin/python3 $out/share/pawsnap/pawsnap.py "\$@"
              EOF
              chmod +x $out/bin/paw
              ln -s paw $out/bin/pawsnap
            '';
            meta = {
              description = "PawSnap - snapshot-based, agent-first version control, not git";
              homepage = "https://github.com/antlerpaw/pawsnap";
              mainProgram = "paw";
            };
          };
        });

      apps = forAllSystems (system: {
        default = {
          type = "app";
          program = "${self.packages.${system}.default}/bin/paw";
        };
      });
    };
}
